# End-to-end and production readiness validation

This repository validates application behavior in CI without exposing private production infrastructure. Infrastructure provisioning remains owned by the separate Terraform workflow/repository.

## Automated pull-request CI

Every pull request runs on GitHub-hosted runners:

- Backend unit and PostgreSQL recovery tests use an ephemeral PostgreSQL service container created inside the GitHub Actions job.
- Python compilation and frontend production build.
- Repository structure verification.
- A live FastAPI process smoke test against a separate ephemeral PostgreSQL 16 service container. It verifies liveness, request-ID propagation, database readiness, diagnostics authentication, and safe upgrade defaults.
- Container build, vulnerability scanning, and SBOM generation in the dedicated container-security workflow.

**Network boundary:** these service containers are disposable databases running within the CI job. They are not your private Azure PostgreSQL server, and the hosted runner is not granted a route, credential, firewall exception, or network access to that private server. No production database endpoint or credential belongs in GitHub-hosted PR CI.

## Optional private staging validation

The `.github/workflows/private-staging-validation.yml` workflow is manual-only. It targets a dedicated self-hosted GitHub Actions runner with labels `self-hosted`, `linux`, and `azure-vnet`, placed in a subnet/network that can resolve and reach the **staging** PostgreSQL private endpoint.

Before using it:

1. Register a dedicated, ephemeral or tightly managed runner in the Azure VNet. Do not put a public-facing runner in the database subnet.
2. Attach a dedicated user-assigned or system-assigned managed identity to the runner VM/host.
3. Create the corresponding Microsoft Entra principal in the **staging** PostgreSQL server and grant only the database permissions required by the application smoke test.
4. Configure the GitHub Actions `private-staging` environment with variables `STAGING_POSTGRES_HOST`, `STAGING_POSTGRES_DB`, `STAGING_POSTGRES_USER` and optional `STAGING_POSTGRES_PORT` (defaults to 5432), plus secret `STAGING_SMOKE_API_KEY`.
5. Restrict who can run the `private-staging` environment workflow. Use a staging database only; never point this workflow at production.

The workflow uses `POSTGRES_AUTH_MODE=managed_identity` and the runner's Azure managed identity. It does not store a PostgreSQL password or production connection string in GitHub. The runner must have outbound access to the required Azure identity endpoints and private DNS resolution for PostgreSQL. This workflow is deliberately not triggered by pull requests, so untrusted PR code cannot execute on the private-network runner.

If no runner with those labels exists, this workflow remains dormant and fails to schedule rather than falling back to a GitHub-hosted runner. Provisioning and securing that runner is an infrastructure task; this PR does not create or expose one.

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
