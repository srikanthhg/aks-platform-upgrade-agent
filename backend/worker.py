from __future__ import annotations

import signal
import time
import traceback

from config import get_settings
from services.job_queue import JobQueue
from services.workflow_service import WorkflowService
from tools.logger import logger

running = True


def stop(*_):
    global running
    running = False


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

settings = get_settings()
queue = JobQueue()
service = WorkflowService(queue=queue)
# Keep the lease longer than the configured maximum Azure operation timeout.
# If the process is killed, an expired job becomes INTERRUPTED, never replayed.
lease_minutes = max(
    settings.cluster_lock_ttl_minutes,
    (settings.upgrade_timeout_seconds // 60) + 30,
)
logger.info("Workflow worker started; job lease is %s minutes", lease_minutes)

while running:
    job = queue.claim(lease_minutes=lease_minutes)
    if not job:
        time.sleep(2)
        continue
    try:
        service.execute_job(job)
        queue.complete(job["id"])
    except Exception as exc:
        logger.error(
            "Workflow job %s failed: %s\n%s",
            job["id"],
            exc,
            traceback.format_exc(),
        )
        # A failed/uncertain operation retains its cluster lock. Do not permit
        # another workflow until the cluster has been inspected and reconciled.
        service.fail_job(job, str(exc))
        queue.fail(job["id"], str(exc), retry=False)

logger.info("Workflow worker stopped")
