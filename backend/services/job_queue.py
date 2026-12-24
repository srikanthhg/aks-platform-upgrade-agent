from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from config import get_settings
from database import connect_db
from psycopg.rows import dict_row


class JobQueue:
    """PostgreSQL-backed queue.

    An expired running job is deliberately marked INTERRUPTED rather than
    automatically re-queued. A worker may have died after Azure accepted an
    AKS operation; replaying the same job could repeat a disruptive action.
    An operator must inspect the actual cluster and explicitly reconcile it.
    """

    def __init__(self):
        self.database_url = get_settings().database_url
        self._init()

    def _init(self):
        with connect_db(self.database_url, autocommit=True) as c:
            c.execute(
                """CREATE TABLE IF NOT EXISTS workflow_jobs(
                    id bigserial PRIMARY KEY,
                    thread_id text NOT NULL,
                    job_type text NOT NULL,
                    payload jsonb NOT NULL,
                    status text NOT NULL DEFAULT 'queued',
                    attempts int NOT NULL DEFAULT 0,
                    lease_until timestamptz,
                    error text,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now()
                )"""
            )
            c.execute(
                "CREATE INDEX IF NOT EXISTS ix_workflow_jobs_claim "
                "ON workflow_jobs(status,lease_until,created_at)"
            )
            c.execute(
                "CREATE INDEX IF NOT EXISTS ix_workflow_jobs_thread "
                "ON workflow_jobs(thread_id,created_at DESC)"
            )

    def enqueue(self, thread_id: str, job_type: str, payload: dict[str, Any]) -> int:
        with connect_db(self.database_url) as c:
            row = c.execute(
                "INSERT INTO workflow_jobs(thread_id,job_type,payload) "
                "VALUES (%s,%s,%s::jsonb) RETURNING id",
                (thread_id, job_type, json.dumps(payload, default=str)),
            ).fetchone()
            c.commit()
            return int(row[0])

    def claim(self, lease_minutes: int = 180) -> dict[str, Any] | None:
        now = datetime.now(timezone.utc)
        lease = now + timedelta(minutes=lease_minutes)
        with connect_db(self.database_url, row_factory=dict_row) as c:
            with c.transaction():
                # Never replay an expired in-flight AKS operation automatically.
                c.execute(
                    """UPDATE workflow_jobs
                       SET status='interrupted',
                           error=COALESCE(error, 'Worker lease expired; manual cluster reconciliation required.'),
                           lease_until=NULL,
                           updated_at=%s
                       WHERE status='running' AND lease_until <= %s""",
                    (now, now),
                )
                row = c.execute(
                    """SELECT * FROM workflow_jobs
                       WHERE status='queued'
                       ORDER BY created_at
                       FOR UPDATE SKIP LOCKED
                       LIMIT 1"""
                ).fetchone()
                if not row:
                    return None
                updated = c.execute(
                    """UPDATE workflow_jobs
                       SET status='running', attempts=attempts+1,
                           lease_until=%s, updated_at=%s
                       WHERE id=%s RETURNING *""",
                    (lease, now, row["id"]),
                ).fetchone()
                return dict(updated)

    def complete(self, job_id: int):
        with connect_db(self.database_url, autocommit=True) as c:
            c.execute(
                "UPDATE workflow_jobs SET status='completed',lease_until=NULL,updated_at=now() WHERE id=%s",
                (job_id,),
            )

    def fail(self, job_id: int, error: str, retry: bool = False):
        # Retries are intentionally opt-in and must only be used for operations
        # proven safe to replay. The AKS worker currently always passes False.
        status = "queued" if retry else "failed"
        with connect_db(self.database_url, autocommit=True) as c:
            c.execute(
                "UPDATE workflow_jobs SET status=%s,error=%s,lease_until=NULL,updated_at=now() WHERE id=%s",
                (status, error[:4000], job_id),
            )

    def latest(self, thread_id: str) -> dict[str, Any] | None:
        with connect_db(self.database_url, row_factory=dict_row) as c:
            row = c.execute(
                "SELECT * FROM workflow_jobs WHERE thread_id=%s ORDER BY created_at DESC LIMIT 1",
                (thread_id,),
            ).fetchone()
            return dict(row) if row else None
