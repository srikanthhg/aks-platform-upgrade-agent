from types import SimpleNamespace

import pytest

from guardrails.policy import WorkflowPolicyViolation, enforce_start_request, evaluate_start_request


def settings(**overrides):
    values = {
        "app_environment": "development",
        "auth_mode": "api_key",
        "allow_real_upgrades": False,
        "default_dry_run": True,
        "allowed_subscription_ids": "",
        "allowed_resource_groups": "",
        "allowed_cluster_names": "",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def payload(**overrides):
    values = {
        "resource_group": "rg-platform",
        "cluster_name": "aks-prod-eastus",
        "subscription_id": "00000000-0000-0000-0000-000000000001",
        "target_version": "1.32.7",
        "dry_run": True,
        "max_surge": "33%",
    }
    values.update(overrides)
    return values


def test_dry_run_is_allowed_when_real_upgrades_are_disabled():
    decision = evaluate_start_request(payload(), settings())
    assert decision.allowed is True


def test_real_upgrade_is_rejected_before_queue_when_feature_flag_is_off():
    with pytest.raises(WorkflowPolicyViolation, match="Real AKS upgrades are disabled"):
        enforce_start_request(payload(dry_run=False), settings())


def test_real_upgrade_requires_explicit_feature_flag():
    decision = evaluate_start_request(payload(dry_run=False), settings(allow_real_upgrades=True))
    assert decision.allowed is True


@pytest.mark.parametrize(
    ("field", "allowed", "requested"),
    [
        ("allowed_subscription_ids", "00000000-0000-0000-0000-000000000002", "00000000-0000-0000-0000-000000000001"),
        ("allowed_resource_groups", "rg-approved", "rg-platform"),
        ("allowed_cluster_names", "aks-approved", "aks-prod-eastus"),
    ],
)
def test_configured_target_allowlists_reject_unapproved_targets(field, allowed, requested):
    request_field = {"allowed_subscription_ids": "subscription_id", "allowed_resource_groups": "resource_group", "allowed_cluster_names": "cluster_name"}[field]
    decision = evaluate_start_request(payload(**{request_field: requested}), settings(**{field: allowed}))
    assert decision.allowed is False
    assert "allowlist" in decision.reason


def test_allowlist_matching_is_case_insensitive():
    decision = evaluate_start_request(
        payload(cluster_name="AKS-PROD-EASTUS"),
        settings(allowed_cluster_names="aks-prod-eastus"),
    )
    assert decision.allowed is True


def test_production_requires_entra_authentication():
    decision = evaluate_start_request(payload(), settings(app_environment="production", auth_mode="api_key"))
    assert decision.allowed is False
    assert "Microsoft Entra ID" in decision.reason


def test_production_requires_explicit_target_allowlists():
    decision = evaluate_start_request(payload(), settings(app_environment="production", auth_mode="entra_id"))
    assert decision.allowed is False
    assert "explicit" in decision.reason


def test_production_allows_entra_dry_run_with_all_target_allowlists():
    decision = evaluate_start_request(
        payload(),
        settings(
            app_environment="production",
            auth_mode="entra_id",
            allowed_subscription_ids="00000000-0000-0000-0000-000000000001",
            allowed_resource_groups="rg-platform",
            allowed_cluster_names="aks-prod-eastus",
        ),
    )
    assert decision.allowed is True
