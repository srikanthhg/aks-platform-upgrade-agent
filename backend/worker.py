from __future__ import annotations

import signal
import threading
import time
import traceback

from config import get_settings
from services.job_queue import JobQueue, LeaseLostError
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

# Short renewable queue leases limit stale ownership after worker death. The
# fencing token prevents a former worker from updating a job after lease loss.
lease_minutes = 3
heartbeat_interval_seconds = 30
logger.info(
    "Workflow worker started; renewable job lease is %s minutes",
    lease_minutes,
)


def maintain_lease(job_id: int, lease_token: str, stop_event: threading.Event, lost_event: threading.Event):
    while not stop_event.wait(heartbeat_interval_seconds):
        try:
            if not queue.heartbeat(job_id, lease_token, lease_minutes=lease_minutes):
                lost_event.set()
                logger.error("Worker lease lost for job %s; refusing to write a terminal queue state", job_id)
                return
        except Exception:
            # Fail closed: if ownership cannot be confirmed, do not overwrite
            # queue state. Lease expiry will transition the job to INTERRUPTED.
            lost_event.set()
            logger.exception("Unable to renew worker lease for job %s", job_id)
            return


while running:
    job = queue.claim(lease_minutes=lease_minutes)
    if not job:
        time.sleep(2)
        continue

    stop_heartbeat = threading.Event()
    lease_lost = threading.Event()
    heartbeat = threading.Thread(
        target=maintain_lease,
        args=(job["id"], job["lease_token"], stop_heartbeat, lease_lost),
        name=f"job-lease-{job['id']}",
        daemon=True,
    )
    heartbeat.start()

    try:
        service.execute_job(job)
        stop_heartbeat.set()
        heartbeat.join(timeout=heartbeat_interval_seconds + 5)
        if lease_lost.is_set():
            # The graph may have reached Azure before ownership was lost.
            # Keep the job/cluster in reconciliation-required state.
            logger.error("Job %s finished after losing its lease; manual reconciliation required", job["id"])
            continue
        queue.complete(job["id"], lease_token=job["lease_token"])
    except Exception as exc:
        stop_heartbeat.set()
        heartbeat.join(timeout=heartbeat_interval_seconds + 5)
        logger.error(
            "Workflow job %s failed: %s\n%s",
            job["id"],
            exc,
            traceback.format_exc(),
        )
        if lease_lost.is_set() or isinstance(exc, LeaseLostError):
            logger.error("Job %s is no longer owned by this worker; leaving it for interruption/reconciliation", job["id"])
            continue
        # A failed/uncertain operation retains its cluster lock. Do not permit
        # another workflow until the cluster has been inspected and reconciled.
        service.fail_job(job, str(exc))
        try:
            queue.fail(job["id"], str(exc), retry=False, lease_token=job["lease_token"])
        except LeaseLostError:
            logger.error("Lease changed while recording failure for job %s", job["id"])

logger.info("Workflow worker stopped")
