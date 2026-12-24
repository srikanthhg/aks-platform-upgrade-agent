from __future__ import annotations

import json
from typing import Any

from database import connect_db


class OperationReconciliationRequired(RuntimeError):
    """A previously started Azure operation must be inspected before retry."""


class UpgradeOperationLedger:
    """Durable idempotency guard for disruptive AKS upgrade submissions.

    The ledger deliberately does not replay an operation left in SUBMITTING or
    UNKNOWN state. Azure may have accepted the request before the worker died.
    """

    def __init__(self):
        with connect_db(autocommit=True) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS upgrade_operations(
                    operation_key text PRIMARY KEY,
                    thread_id text NOT NULL,
                    cluster_key text NOT NULL,
                    operation_type text NOT NULL,
                    target_version text NOT NULL,
                    status text NOT NULL,
                    result jsonb,
                    error text,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now()
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_upgrade_operations_thread "
                "ON upgrade_operations(thread_id, created_at)"
            )

    def begin(
        self,
        *,
        operation_key: str,
        thread_id: str,
        cluster_key: str,
        operation_type: str,
        target_version: str,
    ) -> dict[str, Any] | None:
        with connect_db() as connection:
            with connection.transaction():
                inserted = connection.execute(
                    """INSERT INTO upgrade_operations(
                           operation_key, thread_id, cluster_key, operation_type,
                           target_version, status
                       ) VALUES (%s,%s,%s,%s,%s,'SUBMITTING')
                       ON CONFLICT (operation_key) DO NOTHING
                       RETURNING operation_key""",
                    (operation_key, thread_id, cluster_key, operation_type, target_version),
                ).fetchone()
                if inserted:
                    return None
                row = connection.execute(
                    "SELECT status, result, error FROM upgrade_operations WHERE operation_key=%s FOR UPDATE",
                    (operation_key,),
                ).fetchone()
                if not row:
                    raise RuntimeError("Upgrade operation ledger row disappeared during reservation.")
                status, result, error = row
                if status == "SUCCEEDED":
                    return result
                raise OperationReconciliationRequired(
                    f"Operation {operation_key} is {status}; inspect Azure/AKS state before retry. {error or ''}".strip()
                )

    def succeed(self, operation_key: str, result: dict[str, Any]):
        with connect_db(autocommit=True) as connection:
            cursor = connection.execute(
                """UPDATE upgrade_operations
                   SET status='SUCCEEDED', result=%s::jsonb, error=NULL, updated_at=now()
                   WHERE operation_key=%s AND status='SUBMITTING'""",
                (json.dumps(result, default=str), operation_key),
            )
            if cursor.rowcount != 1:
                raise RuntimeError(f"Could not finalize upgrade operation ledger entry {operation_key}.")

    def mark_unknown(self, operation_key: str, error: str):
        with connect_db(autocommit=True) as connection:
            connection.execute(
                """UPDATE upgrade_operations
                   SET status='UNKNOWN', error=%s, updated_at=now()
                   WHERE operation_key=%s AND status='SUBMITTING'""",
                (error[:4000], operation_key),
            )
