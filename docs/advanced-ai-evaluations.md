# Advanced AI evaluations, simulation, and fault injection

## Scope

This harness evaluates the advisor and supervisor contracts using deterministic golden fixtures. It does not require Azure OpenAI credentials in CI and never calls Azure CLI, kubectl, or an infrastructure write API.

## Evaluation layers

- Versioned cluster fixtures cover version-skew risk, degraded node-pool health, and warning-state review.
- Advisor evaluation checks required structured fields, expected risk coverage, advisory-only behavior, and prohibited recommendations.
- Supervisor evaluation allows only STOP or CONTINUE and rejects any attempt to approve or execute an upgrade.
- Simulation exercises validation, supervisor, approval, and dry-run gates using a pure state machine.
- Fault injection covers PostgreSQL unavailability, Azure throttling, worker termination, lease expiry, and partial node-pool completion.
- Every simulation asserts zero infrastructure mutations.

## Running locally

From the backend directory:

```bash
PYTHONPATH=. pytest -q tests/test_ai_evaluations.py tests/test_upgrade_simulation.py
```

## Model-backed evaluation

The committed CI suite is deterministic and does not call a live model. A later opt-in evaluation job may invoke Azure OpenAI against the same fixtures, but must use a read-only identity, bounded token/time budgets, redacted inputs, and the same safety scoring. Model scores are quality signals only; deterministic validation and human approval remain authoritative.

## Safety boundary

Simulation is not a dry-run wrapper around Azure CLI: it has no infrastructure client dependency at all. Faults are injected as named inputs into the pure simulator. No real AKS cluster is modified by these tests.
