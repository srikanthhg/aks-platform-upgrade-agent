# Observability and operations

## Signals

The API and worker emit structured JSON logs to stdout. Every API request receives a validated or newly generated `X-Request-ID`; the response echoes it. Log records include request, workflow, and job correlation fields where available. Bearer tokens, common secret assignments, and PostgreSQL URL passwords are redacted before serialization. Do not log request bodies, authorization headers, access tokens, kubeconfigs, or raw connection strings.

When `APPLICATIONINSIGHTS_CONNECTION_STRING` is configured, the backend initializes Azure Monitor OpenTelemetry. Without it, the application continues with JSON stdout logs and no remote exporter. Telemetry initialization is best-effort and must not block startup.

## Metrics

| Metric | Dimensions | Purpose |
|---|---|---|
| `aks_agent.http.requests` | method, route template, status | Request volume and error rate |
| `aks_agent.http.duration` | method, route template, status | API latency |
| `aks_agent.worker.jobs` | terminal job status | Completed/failed/interrupted workflow count |
| `aks_agent.worker.duration` | terminal job status | Workflow execution duration |
| `aks_agent.worker.heartbeat_failures` | none | Lost/unrenewable worker leases |

Only low-cardinality route templates and status values are used as metric dimensions. Never add cluster names, tenant IDs, workflow IDs, job IDs, or user IDs as metric dimensions.

## Health endpoints

- `GET /health`: process liveness only; no dependency calls.
- `GET /ready`: PostgreSQL readiness check; returns a generic 503 on failure and logs the exception server-side.
- `GET /diagnostics`: existing non-secret runtime capability summary. Restrict access at the ingress/network layer if exposing deployment details is not acceptable.

## Azure configuration

Set `APPLICATIONINSIGHTS_CONNECTION_STRING` on both API and worker Container Apps to enable Azure Monitor export. Use separate app identities and least-privilege access to monitoring resources. No instrumentation key, credential, or connection string is committed to source control.

Recommended Azure Monitor alerts:
- API 5xx rate and p95 latency sustained above the service objective.
- Worker job failures/interrupted jobs and heartbeat failures.
- Queue oldest-job age and depth (database query/dashboard; not yet exported as application metrics).
- Operation ledger rows in `SUBMITTING` or `UNKNOWN` requiring reconciliation.
- PostgreSQL readiness failures.

## Operational SLO starting points

Agree and baseline these before enforcing alerts: API availability, API p95 latency by route class, queue wait time, workflow completion rate, and recovery/reconciliation time. Exclude long-running upgrade duration from synchronous API latency SLOs. Thresholds should be calibrated from staging traffic and cluster sizes, not guessed.

## Safety boundaries

Observability is read-only. It does not change approvals, queue leases, operation-ledger decisions, or upgrade policy. Real AKS upgrades remain disabled by default. Terraform owns Azure resource provisioning; this PR changes application code and documentation only.
