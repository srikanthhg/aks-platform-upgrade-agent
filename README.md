# AKS Platform Upgrade Agent

A React + FastAPI + PostgreSQL + LangGraph application for controlled AKS platform upgrades. The API accepts authenticated operator requests, PostgreSQL provides durable workflow state, and a separate worker performs deterministic discovery, validation, approval-gated execution, and reporting. Azure OpenAI provides advisory analysis only; it cannot execute infrastructure commands or approve upgrades.

## Architecture and engineering

- [System design](docs/system-design.md) — component responsibilities, workflow, failure model, scaling, security boundaries, and Terraform/application delivery.
- [Architecture overview](docs/architecture.md) — core components and safety model.
- [Harness engineering](docs/harness-engineering.md) — deterministic policy tests, scenario evaluations, fault injection, recovery, and release evidence.
- [Production validation gates](docs/production-validation.md) — staged release criteria.
- [Safe worker recovery ADR](docs/adr/0003-safe-worker-recovery.md) — why expired in-flight AKS operations are interrupted rather than replayed.
- [Azure Container Apps deployment](docs/azure-container-apps.md) — runtime configuration for API, worker, and UI.

## Safety defaults

Keep `ALLOW_REAL_UPGRADES=false` and `DEFAULT_DRY_RUN=true` until the full dry-run workflow, approval/rejection, recovery tests, and a real upgrade on a disposable AKS cluster have passed. Never connect an unvalidated release to production AKS.

## Development

See [local development](docs/local-development.md) and [API documentation](docs/api.md) for setup and endpoint details.
