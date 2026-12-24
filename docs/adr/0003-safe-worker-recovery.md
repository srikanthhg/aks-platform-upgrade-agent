# ADR 0003: Safe recovery for uncertain AKS worker operations

- Status: Accepted
- Date: 2026-12-24

## Context

A worker can terminate after Azure has accepted a control-plane or node-pool operation but before the application records completion. Replaying the same queue job automatically can duplicate or conflict with a disruptive operation. A database lease expiry alone cannot prove that the remote Azure operation did not start.

## Decision

- Queue claims execute only jobs in `queued` state.
- A `running` job whose lease expires is changed to `interrupted`, with an explicit manual-reconciliation message.
- Interrupted jobs are not automatically claimable.
- Workflow failures and uncertain outcomes retain the cluster lock.
- Only known-safe terminal outcomes release the lock automatically.
- Operators must inspect Azure/AKS state and reconcile before any subsequent upgrade workflow.

## Consequences

This favors safety over automatic availability. An interrupted workflow requires operator intervention and can hold a cluster lock until its configured TTL expires. The operational runbook must include how to inspect the cluster operation, validate actual control-plane/node-pool versions, review the workflow checkpoint and audit events, and release/recreate locks only after reconciliation. A future recovery API should enforce a dedicated operator role, record an immutable audit event, and require an explicit reconciliation result.
