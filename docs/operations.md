# Operations runbook

Before every upgrade confirm the change window, backup/restore readiness, Azure-supported target version, PDB disruption capacity, surge capacity, recent warning events, and kube-system health. Start with dry run and review the pre-upgrade report.

The discovery workflow also checks the installed Kubernetes minor version against the upstream Kubernetes lifecycle catalog and sends a Teams alert when the catalog reports that version is within 90 days of EOL or past EOL. This is an upstream lifecycle signal, not a definitive AKS support-plan verdict. Confirm exact regional and support-plan status in Microsoft AKS documentation before planning remediation. The check runs when a workflow discovers a cluster; it is not a scheduled fleet-wide monitor.

Do not automatically retry destructive commands without understanding failures. Preserve workflow ID and audit records. Enable PostgreSQL HA, TLS, backups, point-in-time restore, private networking, monitoring, and tested recovery procedures.

## Recurring upgrade schedules

Configure one five-field cron schedule per cluster and an IANA timezone. The worker evaluates schedules every two seconds. At a due occurrence it discovers the installed Kubernetes version, reads Azure's currently supported upgrade versions, selects/validates the target, and queues the ordinary workflow. Pre-upgrade validation runs inside that workflow. The schedule dispatcher does not call `az aks upgrade` or nodepool upgrade commands.

Every real upgrade still pauses for authenticated human approval bound to the plan hash. Scheduling is not approval. Keep `ALLOW_REAL_UPGRADES=false` and `DEFAULT_DRY_RUN=true` until disposable-cluster validation and production controls are approved. When a worker is down, missed cron ticks are coalesced; the system does not create a backlog of unattended upgrades. Per-occurrence records and queue idempotency protect against duplicate workflow creation after dispatcher restarts.

Pause prevents future occurrences; an occurrence already claimed by a worker may finish dispatching. Cancellation also stops future occurrences. Existing one-time rows from the earlier scheduler schema remain supported. Ensure the dedicated worker Container App has at least one replica and PostgreSQL is reachable privately from both API and worker.
