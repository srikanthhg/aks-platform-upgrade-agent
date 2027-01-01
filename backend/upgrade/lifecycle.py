from __future__ import annotations

from datetime import date, datetime, timezone
from threading import Lock
from time import monotonic
from typing import Any

import requests

from upgrade.versioning import normalize_version

LIFECYCLE_URL = "https://endoflife.date/api/kubernetes.json"
LIFECYCLE_SOURCE = "endoflife.date"
LIFECYCLE_SCOPE = "upstream Kubernetes lifecycle; not Microsoft AKS support-plan status"
_REQUEST_TIMEOUT_SECONDS = 5
_CACHE_TTL_SECONDS = 6 * 60 * 60
_cache_lock = Lock()
_cached_catalog: list[dict[str, Any]] | None = None
_cached_at = 0.0


def _load_catalog() -> list[dict[str, Any]]:
    global _cached_catalog, _cached_at
    now = monotonic()
    with _cache_lock:
        if _cached_catalog is not None and now - _cached_at < _CACHE_TTL_SECONDS:
            return _cached_catalog
        response = requests.get(LIFECYCLE_URL, timeout=_REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
            raise ValueError("Kubernetes lifecycle catalog has an unexpected shape.")
        _cached_catalog = payload
        _cached_at = now
        return payload


def assess_kubernetes_version(
    version: str,
    catalog: list[dict[str, Any]],
    *,
    today: date | None = None,
    warning_days: int = 90,
) -> dict[str, Any]:
    """Assess upstream Kubernetes EOL; this is deliberately not an AKS support-plan verdict."""
    try:
        major, minor, _patch = normalize_version(version)
    except (AttributeError, TypeError, ValueError):
        return _unknown(version, "Installed Kubernetes version is missing or invalid.")

    cycle = f"{major}.{minor}"
    entry = next((item for item in catalog if str(item.get("cycle")) == cycle), None)
    if entry is None:
        return _unknown(version, f"No upstream lifecycle data is available for Kubernetes {cycle}.", cycle)

    eol = entry.get("eol")
    if eol is False:
        status, days_remaining, eol_date = "SUPPORTED", None, None
    elif eol is True:
        status, days_remaining, eol_date = "EOL", None, None
    elif isinstance(eol, str):
        try:
            parsed_eol = date.fromisoformat(eol[:10])
        except ValueError:
            return _unknown(version, f"Lifecycle data for Kubernetes {cycle} contains an invalid EOL date.", cycle)
        current_date = today or datetime.now(timezone.utc).date()
        days_remaining = (parsed_eol - current_date).days
        eol_date = parsed_eol.isoformat()
        if days_remaining < 0:
            status = "EOL"
        elif days_remaining <= warning_days:
            status = "ENDING_SOON"
        else:
            status = "SUPPORTED"
    else:
        return _unknown(version, f"Lifecycle data for Kubernetes {cycle} does not declare an EOL value.", cycle)

    messages = {
        "SUPPORTED": f"Kubernetes {cycle} is not within the upstream EOL alert window.",
        "ENDING_SOON": f"Kubernetes {cycle} reaches upstream end of life in {days_remaining} days ({eol_date}).",
        "EOL": f"Kubernetes {cycle} reached upstream end of life" + (f" on {eol_date}." if eol_date else "."),
    }
    return {
        "status": status,
        "version": version,
        "cycle": cycle,
        "eol_date": eol_date,
        "days_remaining": days_remaining,
        "source": LIFECYCLE_SOURCE,
        "scope": LIFECYCLE_SCOPE,
        "message": messages[status],
    }


def check_kubernetes_version_lifecycle(version: str | None, *, warning_days: int = 90) -> dict[str, Any]:
    if not version:
        return _unknown(version, "AKS discovery did not return an installed Kubernetes version.")
    try:
        return assess_kubernetes_version(version, _load_catalog(), warning_days=warning_days)
    except Exception as exc:
        # Lifecycle data is advisory. An upstream catalog outage must not block cluster discovery or upgrades.
        return _unknown(version, f"Lifecycle data is temporarily unavailable ({type(exc).__name__}).")


def _unknown(version: str | None, message: str, cycle: str | None = None) -> dict[str, Any]:
    return {
        "status": "UNKNOWN",
        "version": version,
        "cycle": cycle,
        "eol_date": None,
        "days_remaining": None,
        "source": LIFECYCLE_SOURCE,
        "scope": LIFECYCLE_SCOPE,
        "message": message,
    }
