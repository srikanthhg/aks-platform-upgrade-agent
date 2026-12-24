# ADR 0004: Renewable worker leases and idempotent AKS submissions

- Status: Proposed
- Date: 2026-12-24

## Context

A fixed queue lease can expire during a long-running Azure CLI operation. A second worker must not be able to overwrite the first worker's queue state, and a retry must not blindly submit an AKS upgrade that Azure may already have accepted.

## Decision

- Each queue claim receives a random fencing token.
- Workers renew their queue lease periodically; heartbeat updates require the current token and a still-valid lease.
- Completion and failure writes are conditional on the claim's fencing token.
- A worker that cannot confirm lease ownership stops writing terminal queue state. The existing expiry path marks the job INTERRUPTED rather than re-queueing it.
- Real control-plane and node-pool submissions use a durable operation ledger keyed by workflow thread, operation type/pool, and target version.
- A successful ledger entry is reused without resubmitting the Azure operation.
- An operation left SUBMITTING or marked UNKNOWN is never automatically replayed. It requires operator inspection and reconciliation.

## Failure semantics

There is no distributed transaction spanning PostgreSQL and Azure Resource Manager. The ledger therefore provides *at-most-once submission attempts by this application*, not mathematical exactly-once execution. If the worker dies after Azure accepts a request but before the ledger records success, the entry remains SUBMITTING and blocks a duplicate submission. Operators must inspect the Azure activity log and AKS state before a future recovery action.

## Consequences

This favors safety over automatic recovery. An uncertain operation can require manual intervention. A future operator recovery endpoint must require a dedicated Entra role, verify Azure operation and cluster state, write an immutable audit record, and require an explicit reconciliation outcome before any retry is permitted.
