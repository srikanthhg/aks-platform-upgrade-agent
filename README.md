# AKS Platform Upgrade Agent

An AI-assisted platform engineering application for discovering, validating, reviewing, approving, and upgrading Azure Kubernetes Service (AKS) clusters. The backend uses **Azure OpenAI** for contextual operational risk analysis and recommendations, while **LangGraph** orchestrates the workflow and deterministic tools perform cluster discovery, validation, and upgrades.

> **Safety default:** real AKS upgrades are disabled. Keep `ALLOW_REAL_UPGRADES=false` until the complete dry-run and disposable-cluster validation gates pass. The LLM is advisory only; it cannot approve or execute upgrades.

## Architecture

```text
Browser (React + Microsoft Entra ID)
        |
        v
FastAPI API ---> PostgreSQL job queue / audit / checkpoints
        |
        v
Dedicated LangGraph worker
        |
        +-- Azure CLI + kubectl ---> AKS discovery and deterministic health checks
        +-- Azure OpenAI GPT-4.1-class ---> Bounded read-only fact tools, risk analysis, recommendations
        +-- Human approval bound to the exact upgrade plan (all real upgrades)
        +-- Deterministic upgrade + post-upgrade validation + report
```

## What makes this AI-assisted?

- The workflow sends real discovered AKS facts—Kubernetes versions, available upgrades, node pools, validation results, and dry-run intent—to an Azure OpenAI chat deployment.
- The model can call a small allowlist of bounded, read-only tools over facts already discovered by deterministic Azure CLI/kubectl agents, then returns operational analysis: summary, risks, recommendations, proposed checks, and missing-information questions.
- The AI analysis is saved into LangGraph state and included in the workflow reports and approval context.
- The application remains safe if Azure OpenAI is unavailable: the AI result is marked `UNAVAILABLE`, while deterministic validation and mandatory human approval for real upgrades remain authoritative.
- The model does not run arbitrary shell commands, Azure CLI, kubectl, change cluster state, bypass validation, or approve its own recommendations.
- Every real upgrade requires an authenticated Entra operator approval bound to a SHA-256 hash of the cluster, target version, node pools, max surge, and validation facts. The executor checks this independently.

## Kubernetes version lifecycle alerts

During cluster discovery, the backend checks the installed Kubernetes minor version against the upstream lifecycle catalog at `https://endoflife.date/api/kubernetes.json`. A version within 90 days of its upstream EOL date is marked `ENDING_SOON`; a version past that date is marked `EOL`. When Teams notifications are enabled, the existing notifier sends an alert for either finding. Catalog/network failures are reported as `UNKNOWN` and do not block discovery or upgrades.

This is an **upstream Kubernetes lifecycle** signal, not a definitive Microsoft AKS support-plan determination. AKS support can vary by Azure region and support plan; verify the exact status in Microsoft's AKS documentation. The check runs during workflow discovery and is not a continuous fleet-wide monitor.

## Repository layout

```text
.
├── backend/          FastAPI API, Azure OpenAI advisor, LangGraph workflow, worker, tests, harness
├── frontend/         React + TypeScript + MSAL UI
├── worker/           Dedicated worker container image
├── scripts/          Azure preflight and API smoke checks
├── docs/             Architecture, system design, deployment, operations, validation
└── .github/          CI, container build, security and contribution files
```

## Configure Azure OpenAI

1. Create or use an Azure AI Foundry / Azure OpenAI resource.
2. Deploy a GPT-4.1-class chat model and note the **deployment name**. Use the deployment name, not merely the model family name.
3. Configure these backend environment variables in the API/worker Container Apps environment:

```dotenv
AI_ADVISOR_ENABLED=true
AZURE_OPENAI_ENDPOINT=https://<resource-name>.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=<chat-deployment-name>
AZURE_OPENAI_API_VERSION=2024-10-21
```

4. Select `AZURE_OPENAI_AUTH_MODE=managed_identity` and grant the API/worker identity **Cognitive Services OpenAI User** on the Azure OpenAI resource. System-assigned identity works when `AZURE_MANAGED_IDENTITY_CLIENT_ID` is unset; set it to the user-assigned identity client ID when using UAMI.
5. For key-based authentication, select `AZURE_OPENAI_AUTH_MODE=api_key` and set `AZURE_OPENAI_API_KEY`. The default `auto` mode uses a supplied key, otherwise Managed Identity. Never commit keys or put them in frontend `VITE_*` variables.
6. PostgreSQL independently supports `POSTGRES_AUTH_MODE=managed_identity` or `POSTGRES_AUTH_MODE=password`. For Managed Identity, configure `POSTGRES_HOST`, `POSTGRES_DB`, and the Entra database principal in `POSTGRES_USER`; enable Entra authentication on Flexible Server, create/grant that principal, and omit both `POSTGRES_PASSWORD` and `DATABASE_URL`. For password mode, set `POSTGRES_PASSWORD` or retain the legacy password-based `DATABASE_URL`.
7. Restart/redeploy the backend and worker with the new configuration. AI analysis runs after deterministic pre-upgrade validation; inspect the workflow report for `ai_advisor.status` (`COMPLETED`, `DISABLED`, or `UNAVAILABLE`).

When the endpoint or deployment is not configured, the advisor reports `DISABLED`; it does not pretend an LLM call occurred. Set `AI_ADVISOR_ENABLED=false` to disable the advisor intentionally.

## Local development

Prerequisites: Python 3.12, Node.js 22, Docker Compose, Azure CLI, kubectl, and optionally kubelogin.

```bash
cp backend/.env.example backend/.env
docker compose up --build
```

Services:

- UI: http://localhost:5173
- API: http://localhost:8000
- API docs: http://localhost:8000/docs
- PostgreSQL: localhost:5432

For local API-key authentication, use the development key configured in `docker-compose.yml`. Configure Azure OpenAI in `backend/.env` to activate model analysis.

## Verify

```bash
make test
make compile
make verify
```

Pull requests run backend tests, Python compilation, frontend build, and repository verification. The current container image build workflow is manually triggered; verify that API, frontend, and worker images are built from the same commit before deploying.

## Deployment

Provision Azure infrastructure with your Terraform implementation. This application repository consumes the provisioned Container Apps, PostgreSQL, identity, network, DNS, monitoring, and secret references; it does not need to run Bicep to deploy the application. Follow [docs/azure-container-apps.md](docs/azure-container-apps.md) for application runtime configuration.

## Engineering references

- [Observability and operations](docs/observability.md) — structured logs, correlation, Azure Monitor metrics, health checks, alert guidance, and SLO baselines.\n- [System design](docs/system-design.md) — component responsibilities, workflow, failure model, scaling, security boundaries, and Terraform/application delivery contract.
- [Architecture overview](docs/architecture.md) — core components and safety model.
- [Harness engineering](docs/harness-engineering.md) — deterministic policy tests, scenario evaluations, fault injection, recovery, and release evidence.
- [Production validation gates](docs/production-validation.md) — staged release criteria.
- [Safe worker recovery ADR](docs/adr/0003-safe-worker-recovery.md; see also [ADR 0004: Renewable worker leases and operation idempotency](docs/adr/0004-renewable-leases-and-operation-idempotency.md)) — why expired in-flight AKS operations are interrupted rather than replayed.

## Production status

This repository is a deployment-ready candidate, not proof that your Azure environment is production validated. Complete [docs/production-validation.md](docs/production-validation.md) against a disposable AKS cluster before enabling real upgrades.

## Recurring AKS upgrade schedules

Operators can configure one recurring five-field cron expression per AKS cluster, with an explicit IANA timezone (for example, `0 18 * * 1-5` and `Asia/Kolkata`). The dashboard supports latest Azure-supported upgrade selection or a pinned target version, and schedules can be listed, paused, resumed, or cancelled.

At each occurrence the worker:
1. Discovers the cluster's current Kubernetes version with Azure CLI.
2. Reads the upgrade versions Azure currently offers for that cluster.
3. Selects the highest offered version or validates the configured pinned version against Azure's current list.
4. Creates a normal queued upgrade workflow; the existing LangGraph pipeline performs pre-upgrade validation and reporting.
5. For every real upgrade, pauses at the authenticated operator approval gate bound to the exact plan. A cron occurrence never calls an AKS upgrade command directly.

Dry-run is the default. Real upgrades still require both `dry_run=false` and server-side `ALLOW_REAL_UPGRADES=true`, followed by a fresh human approval. The model cannot approve. If no Azure-supported upgrade is available, the occurrence is recorded as `NO_UPGRADE_AVAILABLE`. Missed cron ticks during worker downtime are coalesced into one occurrence rather than replayed as a backlog of upgrades. Each occurrence has a durable run record and idempotency key so dispatcher recovery does not create duplicate workflows.

Existing one-time schedule rows created by the earlier PR #29 schema are migrated compatibly and continue to dispatch through the same guarded workflow path. Recurring schedules use PostgreSQL durable state and are dispatched by the dedicated worker; keep at least one worker replica running. API endpoints: `POST/GET /api/v1/scheduled-upgrades`, `DELETE /api/v1/scheduled-upgrades/{id}`, `POST /api/v1/scheduled-upgrades/{id}/pause`, `POST /api/v1/scheduled-upgrades/{id}/resume`, and `GET /api/v1/scheduled-upgrades/{id}/runs`.

