from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import psycopg
from croniter import croniter
from psycopg.rows import dict_row

from database import connect_db
from services.workflow_service import WorkflowService
from tools.audit import write_audit
from tools.azure_cli import AzureCLI
from upgrade.versioning import extract_allowed_versions, normalize_version, validate_target_version


class ScheduledUpgradeNotFoundError(RuntimeError):
    pass


class ScheduledUpgradeConflictError(RuntimeError):
    pass


def next_cron_occurrence(expression: str, timezone_name: str, after: datetime) -> datetime:
    """Return the next occurrence as UTC; cron is evaluated in the configured IANA zone."""
    if not croniter.is_valid(expression):
        raise ValueError("cron_expression must be a valid five-field cron expression.")
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("timezone_name must be a valid IANA timezone, such as Asia/Kolkata.") from exc
    local_after = after.astimezone(zone)
    return croniter(expression, local_after).get_next(datetime).astimezone(timezone.utc)


class ScheduledUpgradeService:
    """Durable recurring scheduler. A cron tick queues a workflow; it never runs an AKS upgrade."""

    def __init__(
        self,
        workflow_service: WorkflowService | None = None,
        azure_cli_factory=AzureCLI,
    ):
        self.workflow_service = workflow_service or WorkflowService()
        self.azure_cli_factory = azure_cli_factory
        self._init()

    def _init(self) -> None:
        with connect_db(autocommit=True) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scheduled_upgrades (
                    id uuid PRIMARY KEY,
                    payload jsonb NOT NULL,
                    cron_expression text,
                    timezone_name text NOT NULL,
                    next_run_at timestamptz,
                    scheduled_at timestamptz,
                    dispatch_lease_until timestamptz,
                    dispatched_at timestamptz,
                    workflow_thread_id text,
                    last_workflow_thread_id text,
                    created_by text NOT NULL,
                    status text NOT NULL DEFAULT 'ACTIVE',
                    last_run_at timestamptz,
                    error text,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now()
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scheduled_upgrade_runs (
                    id uuid PRIMARY KEY,
                    schedule_id uuid NOT NULL REFERENCES scheduled_upgrades(id),
                    scheduled_for timestamptz NOT NULL,
                    status text NOT NULL DEFAULT 'CLAIMED',
                    lease_until timestamptz,
                    workflow_thread_id text,
                    target_version text,
                    current_version text,
                    error text,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now(),
                    UNIQUE(schedule_id, scheduled_for)
                )
            """)
            # Additive compatibility migration for the one-time schedule table created by PR #29.
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS cron_expression text")
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS next_run_at timestamptz")
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS scheduled_at timestamptz")
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS dispatch_lease_until timestamptz")
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS dispatched_at timestamptz")
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS workflow_thread_id text")
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS last_workflow_thread_id text")
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS last_run_at timestamptz")
            conn.execute("ALTER TABLE scheduled_upgrades ALTER COLUMN scheduled_at DROP NOT NULL")
            conn.execute("ALTER TABLE scheduled_upgrades ALTER COLUMN status SET DEFAULT 'ACTIVE'")
            conn.execute("CREATE INDEX IF NOT EXISTS ix_scheduled_upgrades_due ON scheduled_upgrades(status, next_run_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS ix_scheduled_upgrades_next_due ON scheduled_upgrades(status, next_run_at)")
            conn.execute("""CREATE UNIQUE INDEX IF NOT EXISTS ux_scheduled_upgrades_cluster_active
                ON scheduled_upgrades (
                    lower(COALESCE(payload->>'subscription_id', 'default')),
                    lower(payload->>'resource_group'),
                    lower(payload->>'cluster_name')
                ) WHERE status IN ('ACTIVE', 'PAUSED')""")
            conn.execute("CREATE INDEX IF NOT EXISTS ix_scheduled_upgrade_runs_recovery ON scheduled_upgrade_runs(status, lease_until)")

    def create(self, payload: dict[str, Any], actor: str) -> dict[str, Any]:
        expression = payload["cron_expression"].strip()
        if not croniter.is_valid(expression):
            raise ValueError("cron_expression must be a valid five-field cron expression.")
        timezone_name = payload.get("timezone_name") or "UTC"
        now = datetime.now(timezone.utc)
        first_run = next_cron_occurrence(expression, timezone_name, now)
        schedule_id = str(uuid4())
        workflow_payload = {
            key: value for key, value in payload.items()
            if key not in {"cron_expression", "timezone_name"}
        }
        try:
            with connect_db() as conn:
                conn.execute(
                    """INSERT INTO scheduled_upgrades
                       (id, payload, cron_expression, timezone_name, next_run_at, created_by)
                       VALUES (%s, %s::jsonb, %s, %s, %s, %s)""",
                    (schedule_id, json.dumps(workflow_payload, default=str), expression, timezone_name, first_run, actor),
                )
                conn.commit()
        except psycopg.errors.UniqueViolation as exc:
            raise ScheduledUpgradeConflictError(
                "An active or paused recurring schedule already exists for this AKS cluster."
            ) from exc
        write_audit("scheduled_upgrade_created", actor, {
            "schedule_id": schedule_id, "cron_expression": expression,
            "timezone_name": timezone_name, "next_run_at": first_run.isoformat(),
            "cluster_name": workflow_payload.get("cluster_name"),
        })
        return self.get(schedule_id)

    def list(self, limit: int = 100) -> list[dict[str, Any]]:
        with connect_db(row_factory=dict_row) as conn:
            rows = conn.execute(
                """SELECT id::text, payload, cron_expression, timezone_name, COALESCE(next_run_at, scheduled_at) AS next_run_at,
                          created_by, status, last_run_at, COALESCE(last_workflow_thread_id, workflow_thread_id) AS last_workflow_thread_id,
                          error, created_at, updated_at
                   FROM scheduled_upgrades ORDER BY next_run_at LIMIT %s""",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get(self, schedule_id: str) -> dict[str, Any]:
        with connect_db(row_factory=dict_row) as conn:
            row = conn.execute(
                """SELECT id::text, payload, cron_expression, timezone_name, COALESCE(next_run_at, scheduled_at) AS next_run_at,
                          created_by, status, last_run_at, COALESCE(last_workflow_thread_id, workflow_thread_id) AS last_workflow_thread_id,
                          error, created_at, updated_at
                   FROM scheduled_upgrades WHERE id=%s""",
                (schedule_id,),
            ).fetchone()
        if not row:
            raise ScheduledUpgradeNotFoundError(schedule_id)
        return dict(row)

    def cancel(self, schedule_id: str, actor: str) -> dict[str, Any]:
        with connect_db(autocommit=True, row_factory=dict_row) as conn:
            row = conn.execute(
                """UPDATE scheduled_upgrades SET status='CANCELLED', updated_at=now()
                   WHERE id=%s AND status IN ('ACTIVE','PAUSED','SCHEDULED')
                   RETURNING id::text, payload, cron_expression, timezone_name, next_run_at,
                             created_by, status, last_run_at, last_workflow_thread_id,
                             error, created_at, updated_at""",
                (schedule_id,),
            ).fetchone()
        if not row:
            current = self.get(schedule_id)
            raise ScheduledUpgradeConflictError(
                f"Only ACTIVE, PAUSED or legacy SCHEDULED schedules can be cancelled (current status: {current['status']})."
            )
        write_audit("scheduled_upgrade_cancelled", actor, {"schedule_id": schedule_id})
        return dict(row)


    def pause(self, schedule_id: str, actor: str) -> dict[str, Any]:
        with connect_db(autocommit=True, row_factory=dict_row) as conn:
            row = conn.execute(
                """UPDATE scheduled_upgrades SET status='PAUSED', updated_at=now()
                   WHERE id=%s AND status='ACTIVE'
                   RETURNING id::text, payload, cron_expression, timezone_name, next_run_at,
                             created_by, status, last_run_at, last_workflow_thread_id,
                             error, created_at, updated_at""",
                (schedule_id,),
            ).fetchone()
        if not row:
            current = self.get(schedule_id)
            raise ScheduledUpgradeConflictError(
                f"Only ACTIVE schedules can be paused (current status: {current['status']})."
            )
        write_audit("scheduled_upgrade_paused", actor, {"schedule_id": schedule_id})
        return dict(row)

    def resume(self, schedule_id: str, actor: str) -> dict[str, Any]:
        current = self.get(schedule_id)
        if current["status"] != "PAUSED":
            raise ScheduledUpgradeConflictError(
                f"Only PAUSED schedules can be resumed (current status: {current['status']})."
            )
        next_run = next_cron_occurrence(
            current["cron_expression"], current["timezone_name"], datetime.now(timezone.utc)
        )
        with connect_db(autocommit=True, row_factory=dict_row) as conn:
            row = conn.execute(
                """UPDATE scheduled_upgrades SET status='ACTIVE', next_run_at=%s,
                   error=NULL, updated_at=now()
                   WHERE id=%s AND status='PAUSED'
                   RETURNING id::text, payload, cron_expression, timezone_name, next_run_at,
                             created_by, status, last_run_at, last_workflow_thread_id,
                             error, created_at, updated_at""",
                (next_run, schedule_id),
            ).fetchone()
        if not row:
            raise ScheduledUpgradeConflictError("Schedule state changed while it was being resumed.")
        write_audit("scheduled_upgrade_resumed", actor, {
            "schedule_id": schedule_id, "next_run_at": next_run.isoformat()
        })
        return dict(row)

    def list_runs(self, schedule_id: str, limit: int = 50) -> list[dict[str, Any]]:
        # Confirm the schedule exists so an unknown ID is a clean 404.
        self.get(schedule_id)
        with connect_db(row_factory=dict_row) as conn:
            rows = conn.execute(
                """SELECT id::text, schedule_id::text, scheduled_for, status,
                          workflow_thread_id, current_version, target_version, error,
                          created_at, updated_at
                   FROM scheduled_upgrade_runs WHERE schedule_id=%s
                   ORDER BY scheduled_for DESC LIMIT %s""",
                (schedule_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def _claim_one(self) -> dict[str, Any] | None:
        now = datetime.now(timezone.utc)
        with connect_db(row_factory=dict_row) as conn:
            with conn.transaction():
                # First drain legacy one-time schedules created by PR #29.
                legacy = conn.execute(
                    """SELECT id::text AS schedule_id, id::text AS run_id, payload, created_by,
                              scheduled_at AS scheduled_for
                       FROM scheduled_upgrades
                       WHERE scheduled_at IS NOT NULL AND (
                           (status='SCHEDULED' AND scheduled_at <= %s)
                           OR (status='DISPATCHING' AND (dispatch_lease_until IS NULL OR dispatch_lease_until < %s))
                       )
                       ORDER BY scheduled_at
                       FOR UPDATE SKIP LOCKED LIMIT 1""",
                    (now, now),
                ).fetchone()
                if legacy:
                    conn.execute(
                        """UPDATE scheduled_upgrades SET status='DISPATCHING',
                           dispatch_lease_until=%s, updated_at=now() WHERE id=%s""",
                        (now + timedelta(minutes=30), legacy["schedule_id"]),
                    )
                    return {**dict(legacy), "legacy_one_time": True}

                # Recover a recurring occurrence whose dispatcher lease expired.
                run = conn.execute(
                    """SELECT r.id::text AS run_id, r.schedule_id::text, r.scheduled_for,
                              s.payload, s.created_by, s.cron_expression, s.timezone_name,
                              s.status AS schedule_status
                       FROM scheduled_upgrade_runs r
                       JOIN scheduled_upgrades s ON s.id=r.schedule_id
                       WHERE r.status='CLAIMED' AND (r.lease_until IS NULL OR r.lease_until < %s)
                         AND s.status='ACTIVE'
                       ORDER BY r.scheduled_for
                       FOR UPDATE OF r SKIP LOCKED LIMIT 1""",
                    (now,),
                ).fetchone()
                if run:
                    conn.execute(
                        "UPDATE scheduled_upgrade_runs SET lease_until=%s, updated_at=now() WHERE id=%s",
                        (now + timedelta(minutes=30), run["run_id"]),
                    )
                    return dict(run)

                schedule = conn.execute(
                    """SELECT id::text AS schedule_id, payload, created_by, cron_expression,
                              timezone_name, next_run_at
                       FROM scheduled_upgrades
                       WHERE status='ACTIVE' AND next_run_at <= %s
                       ORDER BY next_run_at
                       FOR UPDATE SKIP LOCKED LIMIT 1""",
                    (now,),
                ).fetchone()
                if not schedule:
                    return None
                run_id = str(uuid4())
                scheduled_for = schedule["next_run_at"]
                # Coalesce missed ticks after downtime; never replay a backlog of upgrades.
                following = next_cron_occurrence(
                    schedule["cron_expression"], schedule["timezone_name"], now
                )
                conn.execute(
                    """INSERT INTO scheduled_upgrade_runs
                       (id, schedule_id, scheduled_for, status, lease_until)
                       VALUES (%s, %s, %s, 'CLAIMED', %s)""",
                    (run_id, schedule["schedule_id"], scheduled_for, now + timedelta(minutes=30)),
                )
                conn.execute(
                    """UPDATE scheduled_upgrades SET next_run_at=%s, last_run_at=%s,
                       error=NULL, updated_at=now() WHERE id=%s""",
                    (following, scheduled_for, schedule["schedule_id"]),
                )
                return {
                    **dict(schedule), "run_id": run_id,
                    "scheduled_for": scheduled_for, "schedule_status": "ACTIVE",
                    "legacy_one_time": False,
                }

    def dispatch_one_due(self) -> bool:
        """Discover + validate Azure's offered versions, then enqueue the normal guarded workflow."""
        occurrence = self._claim_one()
        if not occurrence:
            return False
        run_id = occurrence["run_id"]
        schedule_id = occurrence["schedule_id"]
        try:
            payload = dict(occurrence["payload"])
            cli = self.azure_cli_factory(subscription_id=payload.get("subscription_id"))
            details = cli.discover_cluster(payload["resource_group"], payload["cluster_name"])
            current = details.get("kubernetesVersion")
            if not current:
                raise ValueError("Azure did not return the cluster's current Kubernetes version.")
            upgrades = cli.get_available_upgrades(payload["resource_group"], payload["cluster_name"])
            allowed = extract_allowed_versions(upgrades)
            requested = payload.get("target_version")
            if requested:
                target = requested
            elif payload.get("target_version_policy", "latest") == "latest":
                newer = [version for version in allowed if normalize_version(version) > normalize_version(current)]
                if not newer:
                    if occurrence.get("legacy_one_time"):
                        self._finish_legacy(schedule_id, "NO_UPGRADE_AVAILABLE", current_version=current)
                    else:
                        self._finish_run(run_id, "NO_UPGRADE_AVAILABLE", current_version=current)
                    return True
                target = max(newer, key=normalize_version)
            else:
                raise ValueError("A target_version is required when target_version_policy is 'specific'.")
            validate_target_version(current, target, upgrades)

            # This only creates a queued workflow. The normal graph performs preflight validation
            # and pauses at the existing authenticated approval interrupt for every real upgrade.
            result = self.workflow_service.start(
                {**payload, "target_version": target},
                occurrence["created_by"],
                idempotency_key=f"legacy-one-time:{schedule_id}" if occurrence.get("legacy_one_time") else run_id,
            )
            if occurrence.get("legacy_one_time"):
                self._finish_legacy(
                    schedule_id, "DISPATCHED", workflow_thread_id=result["thread_id"],
                    current_version=current, target_version=target,
                )
            else:
                self._finish_run(
                    run_id, "DISPATCHED", workflow_thread_id=result["thread_id"],
                    current_version=current, target_version=target,
                )
                with connect_db(autocommit=True) as conn:
                    conn.execute(
                        "UPDATE scheduled_upgrades SET last_workflow_thread_id=%s, updated_at=now() WHERE id=%s",
                        (result["thread_id"], schedule_id),
                    )
            write_audit("scheduled_upgrade_workflow_created", occurrence["created_by"], {
                "schedule_id": schedule_id, "run_id": run_id, "workflow_thread_id": result["thread_id"],
                "current_version": current, "target_version": target,
                "dry_run": payload.get("dry_run", True), "status": "QUEUED",
            })
        except Exception as exc:
            if occurrence.get("legacy_one_time"):
                self._finish_legacy(schedule_id, "FAILED", error=str(exc)[:4000])
            else:
                self._finish_run(run_id, "FAILED", error=str(exc)[:4000])
            write_audit("scheduled_upgrade_run_failed", occurrence["created_by"], {
                "schedule_id": schedule_id, "run_id": run_id, "error_type": type(exc).__name__,
                "error": str(exc)[:1000],
            })
        return True

    @staticmethod
    def _finish_legacy(
        schedule_id: str, status: str, *, workflow_thread_id: str | None = None,
        current_version: str | None = None, target_version: str | None = None, error: str | None = None,
    ) -> None:
        with connect_db(autocommit=True) as conn:
            conn.execute(
                """UPDATE scheduled_upgrades SET status=%s, workflow_thread_id=%s,
                   last_workflow_thread_id=%s,
                   dispatched_at=CASE WHEN %s='DISPATCHED' THEN now() ELSE dispatched_at END,
                   dispatch_lease_until=NULL, error=%s, updated_at=now()
                   WHERE id=%s AND status='DISPATCHING'""",
                (status, workflow_thread_id, workflow_thread_id, status, error, schedule_id),
            )

    @staticmethod
    def _finish_run(
        run_id: str, status: str, *, workflow_thread_id: str | None = None,
        current_version: str | None = None, target_version: str | None = None, error: str | None = None,
    ) -> None:
        with connect_db(autocommit=True) as conn:
            conn.execute(
                """UPDATE scheduled_upgrade_runs SET status=%s, workflow_thread_id=%s,
                   current_version=%s, target_version=%s, error=%s, lease_until=NULL, updated_at=now()
                   WHERE id=%s AND status='CLAIMED'""",
                (status, workflow_thread_id, current_version, target_version, error, run_id),
            )
