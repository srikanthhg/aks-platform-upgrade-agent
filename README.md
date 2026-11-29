# AKS Platform Upgrade Agent

An AI-assisted platform engineering application for discovering, validating, reviewing, approving, and upgrading Azure Kubernetes Service (AKS) clusters. The backend uses **Azure OpenAI** for contextual operational risk analysis and recommendations, while **LangGraph** orchestrates the workflow and deterministic tools perform cluster discovery, validation, and upgrades.

> **Safety default:** real AKS upgrades are disabled. Keep `ALLOW_REAL_UPGRADES=false` until the complete dry-run and disposable-cluster validation gates pass. The LLM is advisory only; it cannot approve or execute upgrades.

## Architecture

```text
Browser (React + Microsoft Entra ID)
        │
        ▼
FastAPI API ──► PostgreSQL job queue / audit / checkpoints
        │
        ▼
Dedicated LangGraph worker
        │
        ├── Azure CLI + kubectl ──► AKS discovery and deterministic health checks
        │
        ├── Azure OpenAI GPT-4.1-class ──► Bounded read-only fact tools, risk analysis, recommendations
        ├── Human approval bound to the exact upgrade plan (all real upgrades)
        │
        │
        └── Deterministic upgrade + post-upgrade validation + report
```

## What makes this AI-assisted?

- The workflow sends real discovered AKS facts—Kubernetes versions, available upgrades, node pools, validation results, and dry-run intent—to an Azure OpenAI chat deployment.
- The model can call a small allowlist of bounded, read-only tools over facts already discovered by deterministic Azure CLI/kubectl agents, then returns operational analysis: summary, risks, recommendations, proposed checks, and missing-information questions.
- The AI analysis is saved into LangGraph state and included in the workflow reports and approval context.
- The application remains safe if Azure OpenAI is unavailable: the AI result is marked `UNAVAILABLE`, while deterministic validation and mandatory human approval for real upgrades remain authoritative.
- The model does not run arbitrary shell commands, Azure CLI, kubectl, change cluster state, bypass validation, or approve its own recommendations.
- Every real upgrade requires an authenticated Entra operator approval bound to a SHA-256 hash of the cluster, target version, node pools, max surge, and validation facts. The executor checks this independently.

## Repository layout

```text
.
├── backend/          FastAPI API, Azure OpenAI advisor, LangGraph workflow, worker, tests
├── frontend/         React + TypeScript + MSAL UI
├── infra/            Azure Container Apps Bicep
├── scripts/          Azure preflight and API smoke checks
├── docs/             Architecture, deployment, operations, validation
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

4. Prefer managed identity in Azure. Grant the user-assigned identity attached to the API and worker the **Cognitive Services OpenAI User** role on the Azure OpenAI resource. The code uses `DefaultAzureCredential` when `AZURE_OPENAI_API_KEY` is not set.
5. For local development only, you may set `AZURE_OPENAI_API_KEY` to a key stored in your local untracked `.env`. Never commit keys or place them in frontend `VITE_*` variables.
6. Restart/redeploy the backend and worker with the new configuration. AI analysis runs after deterministic pre-upgrade validation; inspect the workflow report for `ai_advisor.status` (`COMPLETED`, `DISABLED`, or `UNAVAILABLE`).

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

CI builds both Docker images and validates Bicep when Azure CLI is available. Run the full test suite before merging this branch.

## Deployment

Follow [docs/azure-container-apps.md](docs/azure-container-apps.md). Production deployment requires Azure Database for PostgreSQL Flexible Server, Azure Container Registry, Azure Container Apps, a user-assigned managed identity, Key Vault for secrets, Microsoft Entra API and SPA registrations, AKS permissions for the worker identity, and Azure OpenAI access for the backend/worker identity.

## Production status

This repository is a deployment-ready candidate, not proof that your Azure environment is production validated. Complete [docs/production-validation.md](docs/production-validation.md) against a disposable AKS cluster before enabling real upgrades.


## Schedule an AKS upgrade

The dashboard supports one-time scheduled upgrades. Select the cluster, target Kubernetes version, and a future local date/time. The browser sends the corresponding UTC timestamp plus its IANA timezone (for example, `Asia/Kolkata`). PostgreSQL is the durable source of truth, so schedules survive API/worker restarts.

The dedicated worker checks for due schedules and enqueues them through the same existing workflow queue. The regular discovery, deterministic validation, Azure OpenAI advisor/supervisor, approval, upgrade, and reporting stages are reused; scheduling does not bypass safety gates. A scheduled real upgrade still pauses for authenticated operator approval when the workflow reaches its approval gate. Dry run remains enabled by default.

Scheduled-upgrade API:
- `POST /api/v1/scheduled-upgrades` — create a one-time schedule.
- `GET /api/v1/scheduled-upgrades` — list schedules.
- `DELETE /api/v1/scheduled-upgrades/{id}` — cancel a schedule that has not started dispatching.

Keep the worker Container App running with at least one replica. It is responsible for dispatching due schedules; if the worker is stopped at the scheduled time, the schedule remains in PostgreSQL and is picked up when the worker resumes. Monitor schedule statuses (`SCHEDULED`, `DISPATCHING`, `DISPATCHED`, `CANCELLED`, `FAILED`) and the linked workflow status. This first version supports one-time schedules, not recurring cron expressions.
