from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import psycopg
from psycopg.rows import dict_row

from config import get_settings
from services.workflow_service import WorkflowService


class ScheduledUpgradeNotFoundError(RuntimeError):
    pass


class ScheduledUpgradeConflictError(RuntimeError):
    pass


class ScheduledUpgradeService:
    """PostgreSQL-backed one-time scheduler, safe across worker restarts."""

    def __init__(self, workflow_service: WorkflowService | None = None):
        self.database_url = get_settings().database_url
        self.workflow_service = workflow_service or WorkflowService()
        self._init()

    def _init(self) -> None:
        with psycopg.connect(self.database_url, autocommit=True) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scheduled_upgrades (
                    id uuid PRIMARY KEY,
                    payload jsonb NOT NULL,
                    scheduled_at timestamptz NOT NULL,
                    timezone_name text NOT NULL,
                    created_by text NOT NULL,
                    status text NOT NULL DEFAULT 'SCHEDULED',
                    workflow_thread_id text,
                    error text,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now(),
                    dispatched_at timestamptz,
                    dispatch_lease_until timestamptz
                )
            """)
            conn.execute("ALTER TABLE scheduled_upgrades ADD COLUMN IF NOT EXISTS dispatch_lease_until timestamptz")
            conn.execute("CREATE INDEX IF NOT EXISTS ix_scheduled_upgrades_due ON scheduled_upgrades(status, scheduled_at)")

    def create(self, payload: dict[str, Any], actor: str) -> dict[str, Any]:
        scheduled_at = payload["scheduled_at"]
        if scheduled_at.tzinfo is None or scheduled_at.utcoffset() is None:
            raise ValueError("scheduled_at must include a timezone offset.")
        scheduled_utc = scheduled_at.astimezone(timezone.utc)
        if scheduled_utc <= datetime.now(timezone.utc):
            raise ValueError("scheduled_at must be in the future.")
        schedule_id = str(uuid4())
        timezone_name = payload.get("timezone_name") or "UTC"
        try:
            ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("timezone_name must be a valid IANA timezone, such as Asia/Kolkata.") from exc
        workflow_payload = {k: v for k, v in payload.items() if k not in {"scheduled_at", "timezone_name"}}
        with psycopg.connect(self.database_url) as conn:
            conn.execute(
                """INSERT INTO scheduled_upgrades
                   (id, payload, scheduled_at, timezone_name, created_by)
                   VALUES (%s, %s::jsonb, %s, %s, %s)""",
                (schedule_id, json.dumps(workflow_payload, default=str), scheduled_utc, timezone_name, actor),
            )
            conn.commit()
        return self.get(schedule_id)

    def list(self, limit: int = 100) -> list[dict[str, Any]]:
        with psycopg.connect(self.database_url, row_factory=dict_row) as conn:
            rows = conn.execute(
                """SELECT id::text, payload, scheduled_at, timezone_name, created_by,
                          status, workflow_thread_id, error, created_at, dispatched_at
                   FROM scheduled_upgrades ORDER BY scheduled_at DESC LIMIT %s""",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get(self, schedule_id: str) -> dict[str, Any]:
        with psycopg.connect(self.database_url, row_factory=dict_row) as conn:
            row = conn.execute(
                """SELECT id::text, payload, scheduled_at, timezone_name, created_by,
                          status, workflow_thread_id, error, created_at, dispatched_at
                   FROM scheduled_upgrades WHERE id=%s""",
                (schedule_id,),
            ).fetchone()
        if not row:
            raise ScheduledUpgradeNotFoundError(schedule_id)
        return dict(row)

    def cancel(self, schedule_id: str) -> dict[str, Any]:
        with psycopg.connect(self.database_url, autocommit=True, row_factory=dict_row) as conn:
            row = conn.execute(
                """UPDATE scheduled_upgrades SET status='CANCELLED', updated_at=now()
                   WHERE id=%s AND status='SCHEDULED'
                   RETURNING id::text, payload, scheduled_at, timezone_name, created_by,
                             status, workflow_thread_id, error, created_at, dispatched_at""",
                (schedule_id,),
            ).fetchone()
        if not row:
            current = self.get(schedule_id)
            raise ScheduledUpgradeConflictError(f"Only SCHEDULED items can be cancelled (current status: {current['status']}).")
        return dict(row)

    def dispatch_one_due(self) -> bool:
        """Atomically claim one due schedule and enqueue its normal workflow."""
        now = datetime.now(timezone.utc)
        with psycopg.connect(self.database_url, row_factory=dict_row) as conn:
            row = conn.execute(
                """SELECT id::text, payload, created_by FROM scheduled_upgrades
                   WHERE (status='SCHEDULED' AND scheduled_at <= %s)
                      OR (status='DISPATCHING' AND dispatch_lease_until < %s)
                   ORDER BY scheduled_at FOR UPDATE SKIP LOCKED LIMIT 1""",
                (now, now),
            ).fetchone()
            if not row:
                conn.commit()
                return False
            conn.execute("UPDATE scheduled_upgrades SET status='DISPATCHING', dispatch_lease_until=%s, updated_at=now() WHERE id=%s", (now + timedelta(minutes=5), row["id"]))
            conn.commit()
        try:
            result = self.workflow_service.start(row["payload"], row["created_by"])
            with psycopg.connect(self.database_url, autocommit=True) as conn:
                conn.execute(
                    """UPDATE scheduled_upgrades SET status='DISPATCHED', workflow_thread_id=%s,
                       dispatched_at=now(), dispatch_lease_until=NULL, updated_at=now(), error=NULL
                       WHERE id=%s AND status='DISPATCHING'""",
                    (result["thread_id"], row["id"]),
                )
        except Exception as exc:
            with psycopg.connect(self.database_url, autocommit=True) as conn:
                conn.execute(
                    """UPDATE scheduled_upgrades SET status='FAILED', error=%s, dispatch_lease_until=NULL, updated_at=now()
                       WHERE id=%s AND status='DISPATCHING'""",
                    (str(exc)[:4000], row["id"]),
                )
        return True
