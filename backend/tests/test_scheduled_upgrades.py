from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from api.models import ScheduleUpgradeRequest


def valid_schedule(**overrides):
    data = {
        "resource_group": "rg-aks",
        "cluster_name": "prod-aks",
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
