# Harness engineering

The harness is a release gate around the agent system. It tests safety, deterministic behavior, model behavior, tool boundaries, failure recovery, and production operability. A successful model response is never considered proof that an infrastructure action is safe.

## Harness layers

1. **Deterministic policy tests** — verify validation routing, approval requirements, plan-hash enforcement, dry-run defaults, and real-upgrade feature flags.
2. **Scenario evaluations** — versioned scenarios in `backend/harness/scenarios.json` exercise safety-critical graph decisions. These run in CI through pytest.
3. **Agent evaluations** — store representative cluster snapshots and expected structured outputs for discovery, validation, AI advisor, and supervisor. Compare model output against policy and schema expectations; model output must remain advisory.
4. **Tool contract tests** — mock Azure CLI, kubectl, PostgreSQL, and notification boundaries. Verify argument allow-lists, timeouts, output parsing, and that LLM code cannot call infrastructure write tools.
5. **Fault injection** — simulate PostgreSQL outage, Azure throttling, CLI timeout, worker termination, expired lease, stale approval, and partial control-plane/node-pool completion.
6. **Recovery tests** — restart API and worker processes at each workflow boundary. An expired in-flight AKS job becomes `INTERRUPTED`; it is never automatically replayed. Inspect actual cluster state before any manual reconciliation.
7. **Release evidence** — publish test results, container scan results, image digest, SBOM, and a deployment smoke-test report for each release.

## Non-negotiable safety invariants

- Failed validation never reaches the upgrade node.
- Warnings and all real upgrades require authenticated human approval.
- Approval is bound to the exact plan hash and expires.
- The server-side `ALLOW_REAL_UPGRADES` flag and request-level `dry_run=false` are both required for a real operation.
- The LLM cannot approve, mutate infrastructure, or bypass deterministic gates.
- An uncertain or interrupted upgrade retains its cluster lock pending reconciliation.
- Control-plane upgrade precedes node-pool upgrades.
- No automatic retry is permitted for an operation that may have reached Azure.

## Current scope and gaps

The initial scenario harness covers graph routing invariants and the expired-job no-replay policy. Model-quality evaluations, recorded AKS fixtures, fault injection, full worker process-kill tests, image scanning, SBOM generation, and release evidence are follow-up milestones. Do not represent these as implemented until corresponding CI jobs and test artifacts exist.
