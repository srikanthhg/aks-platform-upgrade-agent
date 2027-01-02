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
- `GET /diagnostics`: non-secret runtime capability summary. Requires the same authentication as the workflow API.

## Kubernetes version lifecycle alerts

Every workflow discovery checks the installed Kubernetes minor version against the upstream lifecycle catalog at `https://endoflife.date/api/kubernetes.json`. The catalog is cached in each process for six hours. Versions within 90 days of the catalog EOL date are marked `ENDING_SOON`; versions past that date are marked `EOL`. The existing Teams notifier sends an alert for those two states when Teams notifications are enabled. `SUPPORTED` and `UNKNOWN` states do not send alerts. Catalog/network errors produce `UNKNOWN` and never block discovery or an upgrade.

**Scope limitation:** this is an upstream Kubernetes lifecycle signal, not a Microsoft AKS support-plan determination. AKS support can vary by Azure region and support plan; operators must confirm the cluster's exact support status against Microsoft's AKS release/support documentation before acting. This workflow-triggered check is not a continuous fleet monitor; a workflow must run for a cluster to be checked.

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

Version lifecycle alerts are advisory only and do not change upgrade policy, approvals, queue leases, or operation-ledger decisions. Real AKS upgrades remain disabled by default. Terraform owns Azure resource provisioning; this PR changes application code and documentation only.
