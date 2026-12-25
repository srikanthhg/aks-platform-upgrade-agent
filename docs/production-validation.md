# End-to-end and production readiness validation

This repository validates application behavior in CI without accessing a real Azure subscription or AKS cluster. Infrastructure provisioning remains owned by the separate Terraform workflow/repository.

## Automated CI gates

Every pull request runs:

- Backend unit and PostgreSQL recovery tests.
- Python compilation and frontend production build.
- Repository structure verification.
- A live FastAPI process smoke test against a PostgreSQL 16 service container. The smoke test verifies liveness, request-ID propagation, database readiness, authentication on diagnostics, and safe upgrade defaults.
- Container build, vulnerability scanning, and SBOM generation in the dedicated container-security workflow.

The API smoke test is not a substitute for full browser-to-API workflow testing or a disposable AKS upgrade.

## Staging end-to-end checklist

1. Deploy API, frontend, and worker images built from the same immutable commit digest.
2. Verify frontend Entra sign-in, API token audience/issuer validation, and the required operator app role.
3. Verify PostgreSQL connectivity using the selected password or managed-identity mode, TLS, private DNS, and least-privilege grants.
4. Submit a dry-run workflow and verify queueing, worker claim, heartbeat, validation, AI advisory output (or explicit DISABLED/UNAVAILABLE state), report generation, and audit events.
5. Verify approval and rejection paths, including duplicate decisions, expired approval, changed plan hash, missing role, and stale worker fencing token.
6. Restart the API while a job is queued. Restart the worker before claim and during a simulated in-flight operation. Verify interrupted work is never automatically replayed.
7. Verify telemetry correlation across API request, workflow, job, and worker logs; confirm secrets and access tokens are redacted.
8. Exercise PostgreSQL backup restore, queue recovery, alert routing, and operator reconciliation runbooks.

## Disposable AKS validation

Only after staging checks pass, use a disposable AKS cluster and a separately approved change window to validate control-plane-before-node-pool sequencing, Kubernetes version compatibility, surge behavior, node readiness, workload health, and post-upgrade reconciliation. Inject a controlled failure in a non-production environment and verify the operation ledger and cluster lock prevent unsafe replay.

## Release decision

Production approval requires recorded evidence for the above gates, named operational owners, alert routing, backup restore evidence, RPO/RTO, incident and reconciliation runbooks, and reviewed image provenance. Keep `ALLOW_REAL_UPGRADES=false` and `DEFAULT_DRY_RUN=true` until disposable-cluster validation and the production change review are complete. This PR does not deploy resources, enable live upgrades, or modify Terraform/Bicep.
