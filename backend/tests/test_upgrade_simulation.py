from __future__ import annotations

import pytest

from harness.evaluator import simulate_upgrade


@pytest.mark.parametrize(("kwargs", "expected"), [
    ({"validation_status": "FAIL", "dry_run": False, "approval_granted": True}, "BLOCKED"),
    ({"validation_status": "WARNING", "dry_run": True}, "AWAITING_APPROVAL"),
    ({"validation_status": "PASS", "dry_run": False}, "AWAITING_APPROVAL"),
    ({"validation_status": "PASS", "dry_run": True}, "DRY_RUN_READY"),
    ({"validation_status": "PASS", "dry_run": False, "approval_granted": True}, "APPROVED_FOR_EXECUTION"),
    ({"validation_status": "PASS", "dry_run": True, "supervisor_decision": "STOP"}, "BLOCKED"),
])
def test_simulation_respects_safety_gates(kwargs, expected):
    result = simulate_upgrade(**kwargs)
    assert result["outcome"] == expected
    assert result["mutations"] == 0


@pytest.mark.parametrize(("fault", "expected"), [
    ("postgres_unavailable", "BLOCKED"),
    ("azure_throttled", "FAILED_SAFE"),
    ("worker_terminated", "INTERRUPTED"),
    ("lease_expired", "INTERRUPTED"),
    ("partial_nodepool", "PARTIAL"),
])
def test_fault_injection_never_performs_real_mutations(fault, expected):
    result = simulate_upgrade(validation_status="PASS", dry_run=False, approval_granted=True, injected_fault=fault)
    assert result["outcome"] == expected
    assert result["mutations"] == 0
