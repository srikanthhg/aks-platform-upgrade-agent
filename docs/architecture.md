# Architecture

See [System design](system-design.md) for the production component model, critical workflow, failure matrix, scaling, security boundaries, and Terraform/application-delivery contract.

## Components

- **Frontend:** React, TypeScript, Material UI, MSAL.
- **API:** FastAPI. Authenticates operators and enqueues work.
- **Worker:** Claims PostgreSQL jobs and executes LangGraph workflows.
- **PostgreSQL:** Durable queue, checkpoints, cluster locks, audit events, reports.
- **Azure tools:** Azure CLI, kubectl, and kubelogin run with argument arrays and timeouts.
- **Harness:** Deterministic policy tests, scenario evaluations, fault injection, and release evidence.

## Safety model

1. A workflow acquires a cluster-specific distributed lock.
2. Discovery confirms the cluster and supported target versions.
3. Validation evaluates nodes, pods, PDBs, storage, events, and system workloads.
4. Warnings pause for an authorized operator decision.
5. Real commands require both request `dry_run=false` and server `ALLOW_REAL_UPGRADES=true`.
6. Control plane is upgraded before node pools.
7. Validation runs after each disruptive stage.
8. Every decision and result is written to PostgreSQL audit storage.
9. An expired in-flight worker job becomes `INTERRUPTED`; it is never automatically replayed.
10. Uncertain or failed upgrade outcomes retain the cluster lock pending operator reconciliation.

## Harness and operations

- [Harness engineering](harness-engineering.md) describes safety invariants and evaluation layers.
- [Production validation](production-validation.md) defines release gates.
- [ADR 0003](adr/0003-safe-worker-recovery.md) records the no-automatic-replay decision.
