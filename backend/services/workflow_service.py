from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from langgraph.types import Command

from graph.approval import approval_plan_hash
from guardrails.policy import enforce_start_request
from graph.runtime import graph_mutex
from graph.workflow import aks_upgrade_graph
from services.job_queue import JobQueue
from services.locks import ClusterLockConflict, ClusterLockStore
from tools.audit import write_audit
from tools.teams import TeamsNotifier


class WorkflowNotFoundError(RuntimeError):
    pass


class WorkflowConflictError(RuntimeError):
    pass


class WorkflowService:
    def __init__(self, lock_store: ClusterLockStore | None = None, queue: JobQueue | None = None):
        self.lock_store = lock_store or ClusterLockStore()
        self.queue = queue or JobQueue()

    @staticmethod
    def config(thread_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": thread_id}}

    @staticmethod
    def _cluster_key(payload: dict[str, Any]) -> str:
        return f"{payload.get('subscription_id') or 'default'}:{payload['resource_group']}:{payload['cluster_name']}".lower()

    def start(self, payload: dict[str, Any], actor: str, idempotency_key: str | None = None) -> dict[str, Any]:
        # Reject unsafe requests before acquiring locks or placing work on the queue.
        from config import get_settings
        try:
            enforce_start_request(payload, get_settings())
        except PermissionError as exc:
            write_audit(
                "workflow_policy_denied",
                actor=actor,
                details={
                    "resource_group": payload.get("resource_group"),
                    "cluster_name": payload.get("cluster_name"),
                    "subscription_id": payload.get("subscription_id"),
                    "dry_run": payload.get("dry_run", True),
                    "reason": str(exc),
                    "status": "DENIED",
                },
            )
            raise
        if idempotency_key:
            existing = self.queue.find_by_idempotency_key(idempotency_key)
            if existing:
                return self.get(existing["thread_id"])
        thread_id = str(uuid.uuid4())
        cluster_key = self._cluster_key(payload)
        try:
            self.lock_store.acquire(cluster_key, thread_id)
        except ClusterLockConflict as exc:
            if idempotency_key:
                existing = self.queue.find_by_idempotency_key(idempotency_key)
                if existing:
                    return self.get(existing["thread_id"])
            raise WorkflowConflictError(str(exc)) from exc
        state = {
            "cluster": {
                "resource_group": payload["resource_group"],
                "cluster_name": payload["cluster_name"],
                "subscription_id": payload.get("subscription_id"),
            },
            "validation": {},
            "approval": {"status": "NOT_REQUESTED", "approved": False},
            "upgrade": {
                "target_version": payload["target_version"],
                "dry_run": payload.get("dry_run", True),
                "max_surge": payload.get("max_surge", "33%"),
            },
            "reports": {},
            "notifications": {},
            "workflow": {"status": "QUEUED", "current_step": "queued", "thread_id": thread_id, "scheduled": bool(idempotency_key)},
            "error": None,
        }
        try:
            job_payload = {"state": state, "actor": actor, "cluster_key": cluster_key}
            if idempotency_key:
                queued = self.queue.enqueue_idempotent(thread_id, "start", job_payload, idempotency_key)
                if queued["thread_id"] != thread_id:
                    self.lock_store.release(thread_id)
                    return self.get(queued["thread_id"])
            else:
                self.queue.enqueue(thread_id, "start", job_payload)
            write_audit(
                "workflow_queued",
                actor=actor,
                details={
                    "thread_id": thread_id,
                    "cluster_key": cluster_key,
                    "dry_run": state["upgrade"]["dry_run"],
                    "status": "QUEUED",
                },
            )
            return {
                "thread_id": thread_id,
                "status": "QUEUED",
                "paused": False,
                "next_nodes": ["worker"],
                "interrupt": [],
                "state": state,
            }
        except Exception:
            self.lock_store.release(thread_id)
            raise

    def get(self, thread_id: str) -> dict[str, Any]:
        with graph_mutex:
            snapshot = aks_upgrade_graph.get_state(self.config(thread_id))
        job = self.queue.latest(thread_id)
        if not snapshot.values:
            if not job:
                raise WorkflowNotFoundError(thread_id)
            status = {
                "queued": "QUEUED",
                "running": "RUNNING",
                "failed": "FAILED",
                "completed": "COMPLETED",
                "interrupted": "INTERRUPTED",
            }.get(job["status"], job["status"].upper())
            return {
                "thread_id": thread_id,
                "status": status,
                "paused": False,
                "next_nodes": ["worker"] if job["status"] in ("queued", "running") else [],
                "interrupt": [],
                "state": {
                    "workflow": {"status": status, "current_step": "worker_queue"},
                    "error": job.get("error"),
                },
            }
        state = dict(snapshot.values)
        paused = "approval" in snapshot.next
        status = "WAITING_FOR_APPROVAL" if paused else state.get("workflow", {}).get("status", "UNKNOWN")
        if job and job["status"] == "interrupted":
            status = "INTERRUPTED"
            paused = False
            state["workflow"] = {
                **state.get("workflow", {}),
                "status": "INTERRUPTED",
                "current_step": "worker_interrupted",
            }
            state["error"] = job.get("error")
        elif job and job["status"] == "failed":
            status = "FAILED"
            state["workflow"] = {
                **state.get("workflow", {}),
                "status": "FAILED",
                "current_step": "worker_failed",
            }
            state["error"] = job.get("error") or state.get("error")
        elif job and job["status"] in ("queued", "running") and job["job_type"] == "resume":
            status = "APPROVAL_QUEUED"
        interrupts = []
        for task in getattr(snapshot, "tasks", ()):
            for item in getattr(task, "interrupts", ()):
                interrupts.append(getattr(item, "value", item))
        return {
            "thread_id": thread_id,
            "status": status,
            "paused": paused,
            "next_nodes": [] if status in {"INTERRUPTED", "FAILED"} else list(snapshot.next),
            "interrupt": [] if status in {"INTERRUPTED", "FAILED"} else interrupts,
            "state": state,
        }

    def resume(self, thread_id: str, approved: bool, operator: str, comment: str | None) -> dict[str, Any]:
        current = self.get(thread_id)
        if not current["paused"]:
            raise WorkflowConflictError("Workflow is not waiting for approval.")
        latest = self.queue.latest(thread_id)
        if latest and latest["job_type"] == "resume" and latest["status"] in ("queued", "running"):
            raise WorkflowConflictError("An approval decision is already queued.")
        state = current["state"]
        plan_hash = approval_plan_hash(state)
        self.lock_store.refresh(thread_id)
        queued = self.queue.enqueue_decision(
            thread_id,
            {
                "approved": approved,
                "operator": operator,
                "comment": comment,
                "plan_hash": plan_hash,
                "approved_at": datetime.now(timezone.utc).isoformat() if approved else None,
            },
        )
        if queued is None:
            raise WorkflowConflictError("An approval decision is already queued.")
        write_audit(
            "workflow_approval_queued",
            actor=operator,
            details={
                "thread_id": thread_id,
                "approved": approved,
                "comment": comment,
                "plan_hash": plan_hash,
                "status": "APPROVAL_QUEUED",
            },
        )
        current["status"] = "APPROVAL_QUEUED"
        return current

    def execute_job(self, job: dict[str, Any]):
        thread_id = job["thread_id"]
        payload = job["payload"]
        job_type = job["job_type"]
        if job_type == "start":
            with graph_mutex:
                result = aks_upgrade_graph.invoke(payload["state"], config=self.config(thread_id))
        elif job_type == "resume":
            self.lock_store.refresh(thread_id)
            with graph_mutex:
                result = aks_upgrade_graph.invoke(
                    Command(
                        resume={
                            "approved": payload["approved"],
                            "approved_by": payload["operator"],
                            "comment": payload.get("comment"),
                            "plan_hash": payload.get("plan_hash"),
                            "approved_at": payload.get("approved_at"),
                        }
                    ),
                    config=self.config(thread_id),
                )
        else:
            raise ValueError(f"Unsupported job type: {job_type}")
        response = self._response(thread_id, result)
        self._release_if_terminal(thread_id, response)
        write_audit(
            "workflow_job_completed",
            actor=payload.get("actor") or payload.get("operator") or "worker",
            details={"thread_id": thread_id, "job_type": job_type, "status": response["status"]},
        )

    def fail_job(self, job: dict[str, Any], error: str):
        # Failure can occur after Azure accepted a disruptive operation. Retain
        # the cluster lock until an operator has inspected and reconciled state.
        if job["job_type"] == "resume" and job["payload"].get("approved"):
            self.lock_store.hold(job["thread_id"])
        TeamsNotifier().send("AKS workflow failed", "The worker job failed. Check the cluster before retrying.", {"Workflow": job["thread_id"]})
        write_audit(
            "workflow_job_failed",
            actor="worker",
            details={
                "thread_id": job["thread_id"],
                "job_type": job["job_type"],
                "error": error,
                "status": "FAILED",
                "cluster_lock_retained": True,
            },
        )

    def _release_if_terminal(self, thread_id: str, response: dict[str, Any]):
        # Release only known-safe terminal outcomes. FAILED is intentionally
        # excluded because an Azure operation may have partially completed.
        safe_terminal_statuses = {"SUCCEEDED", "DRY_RUN_COMPLETED", "REJECTED", "STOPPED"}
        if not response["paused"] and not response["next_nodes"] and response["status"] in safe_terminal_statuses:
            self.lock_store.release(thread_id)
        state = response.get("state") or {}
        real = not (state.get("upgrade") or {}).get("dry_run", True)
        if response["status"] == "FAILED" and real and (state.get("approval") or {}).get("approved"):
            self.lock_store.hold(thread_id)

    def _response(self, thread_id: str, result: dict[str, Any]) -> dict[str, Any]:
        interrupts = [getattr(item, "value", item) for item in result.get("__interrupt__", [])]
        paused = bool(interrupts)
        status = (
            "WAITING_FOR_APPROVAL"
            if paused
            else result.get("workflow", {}).get("status", result.get("upgrade", {}).get("status", "UNKNOWN"))
        )
        with graph_mutex:
            snapshot = aks_upgrade_graph.get_state(self.config(thread_id))
        return {
            "thread_id": thread_id,
            "status": status,
            "paused": paused,
            "next_nodes": list(snapshot.next),
            "interrupt": interrupts,
            "state": result,
        }
