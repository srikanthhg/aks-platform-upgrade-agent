from __future__ import annotations

import uuid

from config import get_settings
from database import connect_db
from services.job_queue import JobQueue


def test_expired_running_job_becomes_interrupted_and_is_not_reclaimed():
    queue = JobQueue()
    thread_id = str(uuid.uuid4())
    job_id = queue.enqueue(thread_id, "start", {"state": {}, "actor": "test"})

    try:
        claimed = queue.claim(lease_minutes=1)
        assert claimed is not None
        assert claimed["id"] == job_id
        assert claimed["status"] == "running"
        assert claimed["lease_token"]
        assert queue.heartbeat(job_id, claimed["lease_token"], lease_minutes=1) is True
        assert queue.heartbeat(job_id, "stale-fencing-token", lease_minutes=1) is False

        with connect_db(get_settings().database_url, autocommit=True) as connection:
            connection.execute(
                "UPDATE workflow_jobs SET lease_until=now() - interval '1 minute' WHERE id=%s",
                (job_id,),
            )

        # Expiry is a reconciliation event, not permission to replay an AKS operation.
        assert queue.claim(lease_minutes=1) is None
        latest = queue.latest(thread_id)
        assert latest is not None
        assert latest["status"] == "interrupted"
        assert "manual cluster reconciliation" in latest["error"]

        # Repeated polling must not make the interrupted job executable again.
        assert queue.claim(lease_minutes=1) is None
        assert queue.latest(thread_id)["status"] == "interrupted"
    finally:
        with connect_db(get_settings().database_url, autocommit=True) as connection:
            connection.execute("DELETE FROM workflow_jobs WHERE id=%s", (job_id,))



def test_idempotency_key_prevents_duplicate_scheduled_workflow_jobs():
    queue = JobQueue()
    key = f"scheduled-test-{uuid.uuid4()}"
    first_thread = str(uuid.uuid4())
    duplicate_thread = str(uuid.uuid4())
    try:
        first = queue.enqueue_idempotent(
            first_thread, "start", {"state": {}, "actor": "test"}, key
        )
        second = queue.enqueue_idempotent(
            duplicate_thread, "start", {"state": {}, "actor": "test"}, key
        )
        assert first["thread_id"] == first_thread
        assert second["thread_id"] == first_thread
        assert queue.find_by_idempotency_key(key)["thread_id"] == first_thread
    finally:
        with connect_db(get_settings().database_url, autocommit=True) as connection:
            connection.execute("DELETE FROM workflow_jobs WHERE idempotency_key=%s", (key,))
