# Production validation gates

Run these gates in order. Terraform provisioning is managed outside this repository; this application repository consumes the provisioned resource identifiers, identity assignments, network endpoints, and secret references.

## 1. Code and harness

- Run backend tests, Python compilation, frontend build, and repository verification.
- Run versioned deterministic scenarios in `backend/harness/scenarios.json`.
- Verify approval plan-hash and expiry checks, failed-validation stops, and real-upgrade flags.
- Add recorded AKS fixtures and model evaluations before enabling AI-assisted release decisions.
- Run fault-injection tests for PostgreSQL outage, Azure throttling, command timeout, worker termination, stale approval, and partial node-pool completion.

## 2. Images and staging

- Build API, frontend, and worker images from the same immutable commit.
- Scan dependencies and container images; publish SBOM and image digests.
- Deploy to staging Container Apps with separate API and worker identities.
- Verify Entra authentication, PostgreSQL managed identity/password mode, private DNS, TLS, and Azure OpenAI authentication.
- Verify API liveness/readiness and worker health/progress signals.

## 3. Workflow end-to-end

- Login, authorization, workflow submission, status polling, approval, rejection, plan-change rejection, reports, audit events, and Teams notifications.
- Restart API while jobs are queued.
- Restart worker before claim and during a simulated operation.
- Confirm an expired in-flight job becomes `INTERRUPTED` and is not replayed.
- Confirm uncertain failures retain the cluster lock until operator reconciliation.
- Verify PostgreSQL backup and point-in-time restore.

## 4. Disposable AKS upgrade

Run one real upgrade only on a disposable cluster after all previous gates pass. Validate control-plane-before-node-pool sequencing, max surge, post-upgrade health, failed/partial operation handling, actual cluster version reconciliation, and recovery procedures.

## 5. Production release

Only after evidence is reviewed should production deployment be approved. Keep `ALLOW_REAL_UPGRADES=false` and `DEFAULT_DRY_RUN=true` until the disposable-cluster test and operational readiness review succeed. Define RPO/RTO, alert ownership, rollback/recovery runbooks, change windows, and incident escalation before production use.
