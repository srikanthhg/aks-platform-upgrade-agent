from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from api.models import RecurringScheduleRequest
from graph.routing import after_validation_notification
from services.scheduled_upgrades import ScheduledUpgradeService


def valid_request(**overrides):
    payload = {
        "resource_group": "rg-aks",
        "cluster_name": "aks-prod-eastus",
        "target_version_policy": "latest",
        "dry_run": True,
        "cron_expression": "0 18 * * 1-5",
        "timezone_name": "Asia/Kolkata",
    }
    payload.update(overrides)
    return payload


def test_schedule_request_accepts_cron_and_iana_timezone():
    request = RecurringScheduleRequest(**valid_request())
    assert request.cron_expression == "0 18 * * 1-5"
    assert request.timezone_name == "Asia/Kolkata"
    assert request.target_version_policy == "latest"


@pytest.mark.parametrize("expression", ["", "0 25 * * *", "not cron", "* * *"])
def test_schedule_request_rejects_invalid_cron(expression):
    with pytest.raises(ValidationError):
        RecurringScheduleRequest(**valid_request(cron_expression=expression))


def test_specific_target_requires_version():
    with pytest.raises(ValidationError, match="target_version is required"):
        RecurringScheduleRequest(**valid_request(target_version_policy="specific"))


def test_latest_target_policy_rejects_fixed_version():
    with pytest.raises(ValidationError, match="Do not set target_version"):
        RecurringScheduleRequest(**valid_request(target_version="1.32.7"))


def test_real_schedule_still_routes_to_human_approval():
    state = {"upgrade": {"dry_run": False}, "validation": {"status": "PASS"}}
    assert after_validation_notification(state) == "approval_notice"


def test_schedule_dispatch_queues_workflow_and_never_calls_upgrade_commands(monkeypatch):
    import services.scheduled_upgrades as module

    occurrence = {
        "run_id": "run-123",
        "schedule_id": "schedule-123",
        "scheduled_for": datetime(2027, 1, 1, tzinfo=timezone.utc),
        "payload": {
            "resource_group": "rg-aks",
            "cluster_name": "aks-prod-eastus",
            "target_version_policy": "latest",
            "dry_run": True,
        },
        "created_by": "operator@example.com",
    }
    calls = {}

    class FakeAzureCLI:
        def __init__(self, subscription_id=None):
            pass

        def discover_cluster(self, resource_group, cluster_name):
            return {"kubernetesVersion": "1.31.8"}

        def get_available_upgrades(self, resource_group, cluster_name):
            return {"controlPlaneProfile": {"upgrades": [
                {"kubernetesVersion": "1.32.4"},
                {"kubernetesVersion": "1.32.7"},
            ]}}

        def upgrade_control_plane(self, *args, **kwargs):
            raise AssertionError("Cron dispatch must never execute Azure upgrade commands.")

        def upgrade_nodepool(self, *args, **kwargs):
            raise AssertionError("Cron dispatch must never execute Azure upgrade commands.")

    class FakeWorkflowService:
        def start(self, payload, actor, idempotency_key=None):
            calls.update(payload=payload, actor=actor, idempotency_key=idempotency_key)
            return {"thread_id": "workflow-123"}

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, *_args, **_kwargs):
            return None

    service = object.__new__(ScheduledUpgradeService)
    service.workflow_service = FakeWorkflowService()
    service.azure_cli_factory = FakeAzureCLI
    service._claim_one = lambda: occurrence
    monkeypatch.setattr(module, "connect_db", lambda **_kwargs: FakeConnection())
    monkeypatch.setattr(module, "write_audit", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        ScheduledUpgradeService,
        "_finish_run",
        staticmethod(lambda *_args, **_kwargs: None),
    )

    assert service.dispatch_one_due() is True
    assert calls["payload"]["target_version"] == "1.32.7"
    assert calls["actor"] == "operator@example.com"
    assert calls["idempotency_key"] == "run-123"

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from services.scheduled_upgrades import ScheduledUpgradeConflictError, ScheduledUpgradeService


def test_recurring_schedule_persists_pauses_resumes_and_cancels():
    service = ScheduledUpgradeService(workflow_service=object())
    cluster = f"aks-{uuid4().hex[:8]}"
    payload = {
        "resource_group": "rg-scheduler-tests",
        "cluster_name": cluster,
        "target_version_policy": "latest",
        "target_version": None,
        "dry_run": True,
        "max_surge": "33%",
        "cron_expression": "0 18 * * 1-5",
        "timezone_name": "Asia/Kolkata",
    }
    created = service.create(payload, "schedule-test-operator")
    try:
        assert created["status"] == "ACTIVE"
        assert created["next_run_at"] > datetime.now(timezone.utc)
        assert created["cron_expression"] == payload["cron_expression"]

        with pytest.raises(ScheduledUpgradeConflictError, match="already exists"):
            service.create(payload, "schedule-test-operator")

        paused = service.pause(created["id"], "schedule-test-operator")
        assert paused["status"] == "PAUSED"

        resumed = service.resume(created["id"], "schedule-test-operator")
        assert resumed["status"] == "ACTIVE"
        assert resumed["next_run_at"] > datetime.now(timezone.utc)

        cancelled = service.cancel(created["id"], "schedule-test-operator")
        assert cancelled["status"] == "CANCELLED"
    finally:
        from database import connect_db
        with connect_db(autocommit=True) as connection:
            connection.execute("DELETE FROM scheduled_upgrade_runs WHERE schedule_id=%s", (created["id"],))
            connection.execute("DELETE FROM scheduled_upgrades WHERE id=%s", (created["id"],))
