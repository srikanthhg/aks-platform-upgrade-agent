from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config import Settings


class WorkflowPolicyViolation(PermissionError):
    """A deterministic policy rejected a workflow before any Azure work is queued."""


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str


def _csv_set(value: str) -> set[str]:
    return {item.strip().casefold() for item in value.split(",") if item.strip()}


def evaluate_start_request(payload: dict[str, Any], settings: Settings) -> PolicyDecision:
    """Fail closed for real upgrades and enforce configured target allowlists.

    The LLM is not involved in this decision. Empty allowlists mean that a
    particular dimension is not restricted by configuration; production
    operators should populate all three allowlists for tightly scoped access.
    """
    dry_run = payload.get("dry_run", settings.default_dry_run)
    if not isinstance(dry_run, bool):
        return PolicyDecision(False, "dry_run must be a boolean.")

    if not dry_run and not settings.allow_real_upgrades:
        return PolicyDecision(
            False,
            "Real AKS upgrades are disabled by policy. Use dry-run or obtain an approved operational enablement.",
        )

    if settings.app_environment == "production" and settings.auth_mode != "entra_id":
        return PolicyDecision(False, "Production workflows require Microsoft Entra ID authentication.")

    if settings.app_environment == "production" and not all(
        (settings.allowed_subscription_ids.strip(), settings.allowed_resource_groups.strip(), settings.allowed_cluster_names.strip())
    ):
        return PolicyDecision(
            False,
            "Production requires explicit subscription, resource-group and AKS-cluster allowlists.",
        )

    checks = (
        ("subscription_id", settings.allowed_subscription_ids, "subscription"),
        ("resource_group", settings.allowed_resource_groups, "resource group"),
        ("cluster_name", settings.allowed_cluster_names, "AKS cluster"),
    )
    for field, configured, label in checks:
        allowed = _csv_set(configured)
        if not allowed:
            continue
        requested = str(payload.get(field) or "").strip().casefold()
        if not requested or requested not in allowed:
            return PolicyDecision(False, f"The requested {label} is not in the configured allowlist.")

    return PolicyDecision(True, "Request passed deterministic start policy.")


def enforce_start_request(payload: dict[str, Any], settings: Settings) -> None:
    decision = evaluate_start_request(payload, settings)
    if not decision.allowed:
        raise WorkflowPolicyViolation(decision.reason)
