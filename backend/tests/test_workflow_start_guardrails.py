from types import SimpleNamespace

import pytest

from guardrails.policy import WorkflowPolicyViolation
from services.workflow_service import WorkflowService


class RecordingLockStore:
    def __init__(self):
        self.acquired = []

    def acquire(self, cluster_key, thread_id):
        self.acquired.append((cluster_key, thread_id))


class RecordingQueue:
    def __init__(self):
        self.jobs = []

    def enqueue(self, thread_id, job_type, payload):
        self.jobs.append((thread_id, job_type, payload))


def test_denied_real_upgrade_is_rejected_before_lock_or_queue(monkeypatch):
    import config

    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: SimpleNamespace(
            app_environment="development",
            auth_mode="api_key",
            allow_real_upgrades=False,
            allowed_subscription_ids="",
            allowed_resource_groups="",
            allowed_cluster_names="",
            default_dry_run=True,
        ),
    )
    locks = RecordingLockStore()
    queue = RecordingQueue()
    service = WorkflowService(lock_store=locks, queue=queue)

    with pytest.raises(WorkflowPolicyViolation):
        service.start(
            {
                "resource_group": "rg-platform",
                "cluster_name": "aks-prod-eastus",
                "subscription_id": None,
                "target_version": "1.32.7",
                "dry_run": False,
                "max_surge": "33%",
            },
            "operator@example.com",
        )

    assert locks.acquired == []
    assert queue.jobs == []
