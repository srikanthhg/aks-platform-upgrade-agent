# API overview

Base path: `/api/v1`

- `GET /me` — authenticated identity and roles
- `POST /workflows` — queue a workflow
- `GET /workflows/{thread_id}` — workflow state
- `POST /workflows/{thread_id}/approve` — approve a paused warning
- `POST /workflows/{thread_id}/reject` — reject a paused warning
- `GET /workflows/{thread_id}/reports/{stage}` — Markdown report
- `GET /audit?limit=50` — recent audit events

Interactive OpenAPI documentation is available at `/docs`.

## Recurring schedules

- `POST /scheduled-upgrades` — create a per-cluster recurring five-field cron schedule.
- `GET /scheduled-upgrades?limit=100` — list schedules.
- `DELETE /scheduled-upgrades/{id}` — cancel an active, paused, or legacy one-time schedule.
- `POST /scheduled-upgrades/{id}/pause` — pause future occurrences.
- `POST /scheduled-upgrades/{id}/resume` — resume from the next future cron occurrence.
- `GET /scheduled-upgrades/{id}/runs` — inspect occurrence history.

The request includes `resource_group`, `cluster_name`, `cron_expression`, `timezone_name`, `target_version_policy` (`latest` or `specific`), and optional `target_version` for a pinned target. `dry_run` defaults to true. The latest policy selects the highest version in Azure's current `az aks get-upgrades` response; a pinned version is checked against that same live response at dispatch time.
