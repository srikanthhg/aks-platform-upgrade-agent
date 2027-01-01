from datetime import datetime, timezone

import pytest

from services.scheduled_upgrades import next_cron_occurrence


def test_cron_occurrence_respects_asia_kolkata_timezone():
    after = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)
    result = next_cron_occurrence("0 18 * * *", "Asia/Kolkata", after)
    assert result == datetime(2027, 1, 1, 12, 30, tzinfo=timezone.utc)


def test_cron_occurrence_supports_weekday_expression():
    after = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)  # Friday
    result = next_cron_occurrence("30 9 * * 1-5", "Asia/Kolkata", after)
    assert result == datetime(2027, 1, 4, 4, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("expression", ["", "not cron", "* * *", "60 25 * * *"])
def test_invalid_cron_expression_is_rejected(expression):
    with pytest.raises(ValueError, match="cron_expression"):
        next_cron_occurrence(expression, "UTC", datetime(2027, 1, 1, tzinfo=timezone.utc))


def test_invalid_timezone_is_rejected():
    with pytest.raises(ValueError, match="timezone_name"):
        next_cron_occurrence("0 18 * * *", "Mars/Olympus", datetime(2027, 1, 1, tzinfo=timezone.utc))
