# Engineering PR roadmap

This roadmap tracks implementation scope independently from GitHub PR numbering. PR numbers are immutable and cannot be reassigned after a PR is merged.

| Original scope | Status | Implementation tracking |
|---|---|---|
| Worker recovery, harness foundation, system design | Complete | PR #31 |
| Worker heartbeat, distributed locking, idempotency, recovery | Complete | PR #32 |
| Observability, tracing, metrics, structured audit | Complete | PR #33 |
| Advanced AI evaluations, simulation, fault injection | In progress | PR #35 |
| CI/CD hardening, image scanning, SBOM, release automation | Partially complete | PR #34 (merged container scanning and SBOM); release automation remains |
| End-to-end testing and production readiness | Pending | Planned PR #36 |

PR #34 was merged with container supply-chain scanning and SBOM generation. That work belongs to the CI/CD security scope, not the advanced AI evaluation scope. The original PR number cannot be reclaimed, so this roadmap records the actual mapping rather than relabeling history.
