# Operations runbook

Before every upgrade confirm the change window, backup/restore readiness, Azure-supported target version, PDB disruption capacity, surge capacity, recent warning events, and kube-system health. Start with dry run and review the pre-upgrade report.

The discovery workflow also checks the installed Kubernetes minor version against the upstream Kubernetes lifecycle catalog and sends a Teams alert when the catalog reports that version is within 90 days of EOL or past EOL. This is an upstream lifecycle signal, not a definitive AKS support-plan verdict. Confirm exact regional and support-plan status in Microsoft AKS documentation before planning remediation. The check runs when a workflow discovers a cluster; it is not a scheduled fleet-wide monitor.

Do not automatically retry destructive commands without understanding failures. Preserve workflow ID and audit records. Enable PostgreSQL HA, TLS, backups, point-in-time restore, private networking, monitoring, and tested recovery procedures.
