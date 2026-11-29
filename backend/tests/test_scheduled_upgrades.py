from datetime import datetime, timedelta, timezone
from uuid import uuid4

import psycopg
import pytest
from pydantic import ValidationError

from api.models import ScheduleUpgradeRequest
from config import get_settings
from services.scheduled_upgrades import ScheduledUpgradeConflictError, ScheduledUpgradeService


def valid_schedule(**overrides):
    data = {
        "resource_group": "rg-aks",
        "cluster_name": f"prod-{uuid4().hex[:8]}",
        "target_version": "1.32.7",
        "scheduled_at": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
        "timezone_name": "Asia/Kolkata",
        "dry_run": True,
    }
    data.update(overrides)
    return data


def test_schedule_requires_timezone_aware_datetime():
    with pytest.raises(ValidationError, match="timezone"):
        ScheduleUpgradeRequest(**valid_schedule(scheduled_at="2030-01-01T18:00:00"))


def test_schedule_rejects_past_datetime():
    with pytest.raises(ValidationError, match="future"):
        ScheduleUpgradeRequest(**valid_schedule(scheduled_at="2020-01-01T18:00:00+05:30"))


def test_schedule_accepts_future_datetime_and_preserves_timezone():
    request = ScheduleUpgradeRequest(**valid_schedule())
    assert request.scheduled_at.tzinfo is not None
    assert request.timezone_name == "Asia/Kolkata"
    assert request.dry_run is True


def test_schedule_service_persists_and_cancels_schedule():
    service = ScheduledUpgradeService(workflow_service=object())
    created = service.create(ScheduleUpgradeRequest(**valid_schedule()).model_dump(), "test-operator")
    try:
        assert created["status"] == "SCHEDULED"
        assert created["created_by"] == "test-operator"
        assert created["timezone_name"] == "Asia/Kolkata"
        cancelled = service.cancel(created["id"])
        assert cancelled["status"] == "CANCELLED"
        with pytest.raises(ScheduledUpgradeConflictError):
            service.cancel(created["id"])
    finally:
        with psycopg.connect(get_settings().database_url, autocommit=True) as conn:
            conn.execute("DELETE FROM scheduled_upgrades WHERE id=%s", (created["id"],))


def test_due_schedule_dispatches_existing_workflow_queue():
    class FakeWorkflowService:
        def start(self, payload, actor):
            assert payload["cluster_name"].startswith("prod-")
            assert actor == "test-operator"
            return {"thread_id": "scheduled-thread-test"}

    service = ScheduledUpgradeService(workflow_service=FakeWorkflowService())
    created = service.create(ScheduleUpgradeRequest(**valid_schedule()).model_dump(), "test-operator")
    try:
        with psycopg.connect(get_settings().database_url, autocommit=True) as conn:
            conn.execute("UPDATE scheduled_upgrades SET scheduled_at=now() - interval '1 minute' WHERE id=%s", (created["id"],))
        assert service.dispatch_one_due() is True
        dispatched = service.get(created["id"])
        assert dispatched["status"] == "DISPATCHED"
        assert dispatched["workflow_thread_id"] == "scheduled-thread-test"
        assert service.dispatch_one_due() is False
    finally:
        with psycopg.connect(get_settings().database_url, autocommit=True) as conn:
            conn.execute("DELETE FROM scheduled_upgrades WHERE id=%s", (created["id"],))
