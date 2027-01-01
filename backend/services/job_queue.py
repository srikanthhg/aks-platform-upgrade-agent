from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from config import get_settings
from database import connect_db
from psycopg.rows import dict_row


class LeaseLostError(RuntimeError):
    """Raised when a worker no longer owns the queue job lease."""


class JobQueue:
    """PostgreSQL-backed queue with renewable, fenced worker leases.

    Expired in-flight AKS jobs become INTERRUPTED and are never automatically
    replayed. Each claim receives a fresh fencing token; only that claimant can
    heartbeat or complete/fail the job.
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
                    lease_token text,
                    error text,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now()
                )"""
            )
            # Safe additive migration for databases created before fencing tokens.
            c.execute("ALTER TABLE workflow_jobs ADD COLUMN IF NOT EXISTS lease_token text")
            c.execute("ALTER TABLE workflow_jobs ADD COLUMN IF NOT EXISTS idempotency_key text")
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_workflow_jobs_idempotency ON workflow_jobs(idempotency_key) WHERE idempotency_key IS NOT NULL")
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


    def find_by_idempotency_key(self, idempotency_key: str) -> dict[str, Any] | None:
        with connect_db(self.database_url, row_factory=dict_row) as c:
            row = c.execute(
                "SELECT id, thread_id, job_type, status, payload FROM workflow_jobs WHERE idempotency_key=%s",
                (idempotency_key,),
            ).fetchone()
            return dict(row) if row else None

    def enqueue_idempotent(
        self, thread_id: str, job_type: str, payload: dict[str, Any], idempotency_key: str
    ) -> dict[str, Any]:
        """Insert one workflow per scheduled occurrence, returning the existing job on retry."""
        with connect_db(self.database_url, row_factory=dict_row) as c:
            with c.transaction():
                row = c.execute(
                    """INSERT INTO workflow_jobs(thread_id,job_type,payload,idempotency_key)
                       VALUES (%s,%s,%s::jsonb,%s)
                       ON CONFLICT (idempotency_key) WHERE idempotency_key IS NOT NULL DO NOTHING
                       RETURNING id, thread_id, job_type, status, payload""",
                    (thread_id, job_type, json.dumps(payload, default=str), idempotency_key),
                ).fetchone()
                if row:
                    return dict(row)
                existing = c.execute(
                    "SELECT id, thread_id, job_type, status, payload FROM workflow_jobs WHERE idempotency_key=%s",
                    (idempotency_key,),
                ).fetchone()
                if not existing:
                    raise RuntimeError("Unable to resolve workflow idempotency key after insert conflict.")
                return dict(existing)

    def enqueue_decision(self, thread_id: str, payload: dict[str, Any]) -> int | None:
        """Queue an approve/reject job unless one is already pending."""
        with connect_db(self.database_url) as c:
            with c.transaction():
                c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (thread_id,))
                pending = c.execute(
                    "SELECT 1 FROM workflow_jobs WHERE thread_id=%s AND job_type='resume' "
                    "AND status IN ('queued','running')",
                    (thread_id,),
                ).fetchone()
                if pending:
                    return None
                row = c.execute(
                    "INSERT INTO workflow_jobs(thread_id,job_type,payload) "
                    "VALUES (%s,'resume',%s::jsonb) RETURNING id",
                    (thread_id, json.dumps(payload, default=str)),
                ).fetchone()
                return int(row[0])

    def claim(self, lease_minutes: int = 180) -> dict[str, Any] | None:
        now = datetime.now(timezone.utc)
        lease = now + timedelta(minutes=lease_minutes)
        token = str(uuid.uuid4())
        with connect_db(self.database_url, row_factory=dict_row) as c:
            with c.transaction():
                # Never replay an expired in-flight AKS operation automatically.
                c.execute(
                    """UPDATE workflow_jobs
                       SET status='interrupted',
                           error=COALESCE(error, 'Worker lease expired; manual cluster reconciliation required.'),
                           lease_until=NULL, lease_token=NULL, updated_at=%s
                       WHERE status='running' AND lease_until <= %s""",
                    (now, now),
                )
                # Interrupted jobs need manual reconciliation, so their cluster locks must not expire.
                if c.execute("SELECT to_regclass('cluster_locks') AS t").fetchone()["t"]:
                    c.execute(
                        "UPDATE cluster_locks SET expires_at='infinity' WHERE thread_id IN "
                        "(SELECT thread_id FROM workflow_jobs WHERE status='interrupted' AND job_type='resume')"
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
                           lease_until=%s, lease_token=%s, updated_at=%s
                       WHERE id=%s RETURNING *""",
                    (lease, token, now, row["id"]),
                ).fetchone()
                return dict(updated)

    def heartbeat(self, job_id: int, lease_token: str, lease_minutes: int = 180) -> bool:
        """Extend a lease only when the caller still owns its fencing token."""
        lease = datetime.now(timezone.utc) + timedelta(minutes=lease_minutes)
        with connect_db(self.database_url, autocommit=True) as c:
            result = c.execute(
                """UPDATE workflow_jobs
                   SET lease_until=%s, updated_at=now()
                   WHERE id=%s AND status='running' AND lease_token=%s
                     AND lease_until > now()""",
                (lease, job_id, lease_token),
            )
            return result.rowcount == 1

    def complete(self, job_id: int, lease_token: str):
        with connect_db(self.database_url, autocommit=True) as c:
            result = c.execute(
                "UPDATE workflow_jobs SET status='completed',lease_until=NULL,lease_token=NULL,updated_at=now() "
                "WHERE id=%s AND status='running' AND lease_token=%s",
                (job_id, lease_token),
            )
            if result.rowcount != 1:
                raise LeaseLostError(f"Worker no longer owns job {job_id}; completion was not recorded.")

    def fail(self, job_id: int, error: str, lease_token: str, retry: bool = False):
        # Retries are intentionally opt-in and must only be used for operations
        # proven safe to replay. The AKS worker currently always passes False.
        status = "queued" if retry else "failed"
        with connect_db(self.database_url, autocommit=True) as c:
            result = c.execute(
                "UPDATE workflow_jobs SET status=%s,error=%s,lease_until=NULL,lease_token=NULL,updated_at=now() "
                "WHERE id=%s AND status='running' AND lease_token=%s",
                (status, error[:4000], job_id, lease_token),
            )
            if result.rowcount != 1:
                raise LeaseLostError(f"Worker no longer owns job {job_id}; failure state was not overwritten.")

    def latest(self, thread_id: str) -> dict[str, Any] | None:
        with connect_db(self.database_url, row_factory=dict_row) as c:
            row = c.execute(
                "SELECT * FROM workflow_jobs WHERE thread_id=%s ORDER BY created_at DESC LIMIT 1",
                (thread_id,),
            ).fetchone()
            return dict(row) if row else None
