# Production guardrails and readiness

## Enforced in the application

- Workflow start requests are evaluated by deterministic policy code before a cluster lock is acquired or a worker job is queued.
- Real upgrades are rejected unless `ALLOW_REAL_UPGRADES=true`; the default remains `false`.
- Production workflow starts require Microsoft Entra ID authentication.
- Exact-match allowlists restrict subscription IDs, resource groups and AKS cluster names when configured. All three are mandatory for production workflow admission.
- Request validation rejects malformed subscription IDs, non-DNS-compatible AKS cluster names and max-surge values outside 1–100.
- Existing execution-time controls remain in force: supported-version validation, pre-upgrade health checks, human approval, approval expiry, approval-plan fingerprint, operation ledger and post-upgrade health checks.

## Configuration

Use comma-separated values for each optional allowlist:

```dotenv
ALLOW_REAL_UPGRADES=false
DEFAULT_DRY_RUN=true
ALLOWED_SUBSCRIPTION_IDS=<approved-subscription-guid>
ALLOWED_RESOURCE_GROUPS=<approved-resource-group>
ALLOWED_CLUSTER_NAMES=<approved-aks-name>
```

Leave `ALLOW_REAL_UPGRADES=false` until the staging validation and operational approval gates below are complete. Empty allowlists do not restrict that dimension in non-production environments. Production admission fails closed unless all three allowlists are populated.

## Required before production real-upgrade enablement

1. Configure Entra ID in production and verify operator role assignment and least-privilege Azure RBAC.
2. Populate subscription, resource-group and cluster allowlists with only approved targets.
3. Keep PostgreSQL private; validate private DNS, VNet routing and managed-identity database access from the deployed API and worker.
4. Verify the API and worker use managed identity with only required AKS permissions. Do not grant subscription-wide Contributor as a shortcut.
5. Run the complete backend and frontend CI suite, dependency and container scans, and resolve all findings.
6. Run end-to-end dry-run and fault-injection tests against a disposable AKS cluster, including worker restart, approval expiry, stale approval hash, lock contention and ambiguous Azure CLI timeout.
7. Perform a real upgrade rehearsal on a disposable/staging cluster and verify control-plane/nodepool ordering, health checks, operation-ledger recovery and operator escalation.
8. Verify backup/restore, alert routing, audit retention, incident runbooks, capacity limits and rollback/recovery procedures.
9. Obtain an explicit change approval before setting `ALLOW_REAL_UPGRADES=true` in any production environment.

## Important limitation

Passing application tests or merging this PR does not establish production readiness. Azure tenant configuration, network isolation, role assignments, private connectivity, operational rehearsals and recovery evidence must be verified in the target environment. The application does not claim that an AKS upgrade can always be rolled back; recovery may require forward-fix or restore procedures.
