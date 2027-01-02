from datetime import datetime, timezone

import pytest

from graph import nodes


def base_state():
    return {
        "cluster": {"cluster_name": "aks-test", "resource_group": "rg-test", "nodepools": []},
        "upgrade": {"target_version": "1.32.7", "dry_run": False},
        "validation": {"status": "PASS", "warnings": []},
    }


def test_approval_rejects_string_false_instead_of_coercing_to_true(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "interrupt",
        lambda _: {"approved": "false", "approved_by": "operator", "approved_at": datetime.now(timezone.utc).isoformat()},
    )
    with pytest.raises(PermissionError, match="boolean"):
        nodes.approval_node(base_state())


def test_approval_rejects_non_string_comment(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "interrupt",
        lambda _: {"approved": False, "comment": {"unexpected": "object"}},
    )
    with pytest.raises(PermissionError, match="comment"):
        nodes.approval_node(base_state())


def test_approval_accepts_explicit_rejection(monkeypatch):
    monkeypatch.setattr(nodes, "interrupt", lambda _: {"approved": False, "comment": "Not this window"})
    result = nodes.approval_node(base_state())
    assert result["approval"]["approved"] is False
    assert result["approval"]["status"] == "REJECTED"
