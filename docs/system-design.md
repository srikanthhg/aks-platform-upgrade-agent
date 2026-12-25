# Production system design

## Logical architecture

```mermaid
flowchart LR
  U[Operator] --> UI[React UI + MSAL]
  UI --> API[FastAPI API]
  API --> ID[Microsoft Entra ID]
  API --> DB[(PostgreSQL)]
  DB --> Q[Durable workflow queue]
  Q --> W[Dedicated LangGraph worker]
  W --> CP[(LangGraph checkpoints)]
  W --> T[Restricted Azure CLI / kubectl tools]
  T --> AKS[Target AKS clusters]
  W --> AOAI[Azure OpenAI advisory]
  W --> AUD[Audit + reports]
  API --> OBS[OpenTelemetry / App Insights]
  W --> OBS
  H[Evaluation + fault-injection harness] --> CI[CI / release gates]
  CI --> IMG[Versioned container images]
  IMG --> API
  IMG --> W
  IMG --> UI
```

Terraform owns cloud resource provisioning. Application delivery consumes the resulting endpoints, identity client IDs, network configuration, and secret references; application CI must not create or mutate Terraform infrastructure.

## Component responsibilities

- **UI:** operator experience, Entra sign-in, workflow status, approvals, reports.
- **API:** authenticate and authorize every request, validate payloads, enqueue durable work, expose status and audit views. It does not execute long-running AKS operations.
- **Worker:** execute one durable workflow at a time per claimed job; use restricted tools and persist checkpoints.
- **PostgreSQL:** durable queue, LangGraph checkpoints, distributed cluster locks, audit events, and reports. Enable HA/backups and test point-in-time recovery.
- **Deterministic policy:** discovery, version compatibility, health validation, approval checks, plan hash, and execution guardrails.
- **Azure OpenAI:** advisory analysis only. It has no direct infrastructure write capability.
- **Observability:** correlated traces/logs/metrics keyed by workflow ID, job ID, cluster identity, and deployment revision.
- **Harness:** policy tests, scenario evaluations, fault injection, and release evidence.

## Critical workflow

1. Authenticate the operator with Entra ID and verify the required application role.
2. Validate request fields and acquire a cluster-scoped distributed lock.
3. Enqueue a durable job and return its workflow ID.
4. Worker claims the job and runs discovery, deterministic validation, advisory analysis, and reporting.
5. Failed validation stops. Warnings or any real upgrade pause for authenticated human approval.
6. Approval is bound to the canonical plan hash and a short expiry.
7. The executor revalidates the plan and safety flags, upgrades the control plane first, then node pools.
8. Post-upgrade validation, audit, reports, and notifications complete the workflow.

## Failure and recovery model

| Failure | Required behavior |
|---|---|
| API restart | Durable queued jobs remain in PostgreSQL |
| Worker restart before claim | Queued job remains claimable |
| Worker crash during an Azure operation | Expired job becomes INTERRUPTED; never auto-replay |
| PostgreSQL unavailable | Fail closed; do not start infrastructure actions |
| Azure throttling or timeout | Record uncertain result; inspect Azure operation and cluster state |
| Approval expired or plan changed | Reject and request fresh approval |
| Duplicate request for same cluster | Reject while a valid cluster lock exists |
| Partial node-pool upgrade | Stop; reconcile each pool's actual version before proceeding |
| Model unavailable or invalid output | Follow deterministic policy; never infer approval |

## Scaling and availability

- Scale API and worker independently.
- Keep one active job per cluster using a database-enforced lock.
- Do not run multiple workers against the same workflow thread concurrently.
- Use PostgreSQL connection limits/pooling deliberately; checkpoint and queue connections need separate lifecycle/health treatment.
- Add worker heartbeat and lease renewal before increasing job duration or worker replicas.
- Set Container Apps probes to distinguish process liveness from dependency readiness.
- Use zone-resilient PostgreSQL where available and define tested RPO/RTO targets.

## Security boundaries

- Use separate managed identities for UI (if required), API, and worker; grant the worker only the AKS permissions it needs.
- Use Entra application roles for operator actions and a distinct privileged role for future reconciliation/unlock operations.
- Keep Azure OpenAI credentials and PostgreSQL secrets server-side.
- Restrict egress and private network paths to required services.
- Never pass arbitrary user/model strings to a shell; use argument arrays and validated resource identifiers.
- Keep audit events for requests, approvals, decisions, tool operations, and recovery actions.

## Deployment contract

Terraform provisions Container Apps environment, apps, identities, role assignments, PostgreSQL, networking, DNS, monitoring, and secret references. GitHub Actions builds/tests/scans/publishes immutable images and deploys those image digests using configured resource identifiers. No Bicep is required by this application repository.

## Readiness gates

A production release requires CI tests, scenario harness, all three image builds, image vulnerability scan, staging smoke tests, worker restart/fault-injection tests, Entra/managed-identity verification, and a successful real upgrade on a disposable AKS cluster. Production upgrade enablement remains disabled until the release evidence is reviewed.


## Worker lease and upgrade-operation safety

The worker claims a PostgreSQL queue row with a random fencing token and renews the lease every 30 seconds. Heartbeat, completion, and failure writes are conditional on the current token. A stale worker cannot overwrite the state owned by a newer claim. If ownership cannot be confirmed, the worker stops writing terminal queue state and the existing expiry policy moves the job to INTERRUPTED.

Real AKS control-plane and node-pool submissions are guarded by a durable PostgreSQL operation ledger. The operation key is deterministic within a workflow and target operation. A previously successful operation is reused; a SUBMITTING or UNKNOWN operation blocks automatic replay. Because PostgreSQL and Azure Resource Manager do not share a transaction, this is an at-most-once application submission guard, not exactly-once execution. Uncertain outcomes require operator reconciliation.
