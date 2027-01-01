from datetime import date

import pytest

from upgrade.lifecycle import assess_kubernetes_version, check_kubernetes_version_lifecycle


@pytest.mark.parametrize(
    ("version", "today", "expected"),
    [
        ("1.32.4", date(2026, 1, 1), "SUPPORTED"),
        ("v1.31.9", date(2026, 1, 1), "ENDING_SOON"),
        ("1.30.7", date(2026, 1, 1), "EOL"),
    ],
)
def test_assesses_upstream_kubernetes_lifecycle(version, today, expected):
    catalog = [
        {"cycle": "1.32", "eol": "2027-01-01"},
        {"cycle": "1.31", "eol": "2026-02-01"},
        {"cycle": "1.30", "eol": "2025-12-01"},
    ]
    result = assess_kubernetes_version(version, catalog, today=today, warning_days=90)
    assert result["status"] == expected
    assert result["scope"].startswith("upstream Kubernetes lifecycle")
    assert result["source"] == "endoflife.date"


def test_unknown_when_cycle_is_missing_from_catalog():
    result = assess_kubernetes_version("1.99.1", [], today=date(2026, 1, 1))
    assert result["status"] == "UNKNOWN"


def test_unknown_when_version_is_invalid():
    result = assess_kubernetes_version("not-a-version", [], today=date(2026, 1, 1))
    assert result["status"] == "UNKNOWN"


def test_catalog_failure_is_non_blocking(monkeypatch):
    import upgrade.lifecycle as lifecycle

    monkeypatch.setattr(lifecycle, "_load_catalog", lambda: (_ for _ in ()).throw(TimeoutError()))
    result = check_kubernetes_version_lifecycle("1.32.1")
    assert result["status"] == "UNKNOWN"
    assert "temporarily unavailable" in result["message"]
