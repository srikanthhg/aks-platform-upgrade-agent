from types import SimpleNamespace

import pytest

from agents.upgrade import UpgradeAgent


def test_real_upgrade_cannot_run_without_fresh_human_approval(monkeypatch):
    monkeypatch.setattr(
        "agents.upgrade.get_settings",
        lambda: SimpleNamespace(
            allow_real_upgrades=True,
            default_dry_run=True,
            approval_ttl_minutes=30,
        ),
    )
    state = {
        "cluster": {
            "resource_group": "rg-prod",
            "cluster_name": "aks-prod",
            "details": {"kubernetesVersion": "1.31.8"},
            "available_upgrades": {
                "controlPlaneProfile": {"upgrades": [{"kubernetesVersion": "1.32.7"}]}
            },
            "nodepools": [],
        },
        "upgrade": {"target_version": "1.32.7", "dry_run": False},
        "validation": {"status": "PASS"},
        "approval": {"approved": False},
    }
    with pytest.raises(PermissionError, match="Human approval is required for every real AKS upgrade"):
        UpgradeAgent().run(state)
