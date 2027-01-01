from __future__ import annotations

import signal
import threading
import time
import traceback

from config import get_settings
from services.job_queue import JobQueue, LeaseLostError
from services.workflow_service import WorkflowService
from services.scheduled_upgrades import ScheduledUpgradeService
from telemetry import initialize_telemetry, record_heartbeat_failure, record_worker_job, reset_log_context, set_log_context
from tools.logger import logger

running = True


def stop(*_):
    global running
    running = False


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

settings = get_settings()
initialize_telemetry(settings.applicationinsights_connection_string, "worker")
queue = JobQueue()
service = WorkflowService(queue=queue)
scheduler = ScheduledUpgradeService(workflow_service=service)


def dispatch_schedules():
    while running:
        try:
            scheduler.dispatch_one_due()
        except Exception:
            logger.exception("Recurring schedule dispatcher failed")
        time.sleep(2)


scheduler_thread = threading.Thread(
    target=dispatch_schedules, name="recurring-schedule-dispatcher", daemon=True
)
scheduler_thread.start()

lease_minutes = 3
heartbeat_interval_seconds = 30
logger.info("Workflow worker started; renewable job lease is %s minutes", lease_minutes)


def maintain_lease(job_id: int, lease_token: str, stop_event: threading.Event, lost_event: threading.Event):
    while not stop_event.wait(heartbeat_interval_seconds):
        try:
            service.lock_store.refresh_running(job_id)
            if not queue.heartbeat(job_id, lease_token, lease_minutes=lease_minutes):
                lost_event.set()
                record_heartbeat_failure()
                logger.error("Worker lease lost; refusing to write a terminal queue state")
                return
        except Exception:
            lost_event.set()
            record_heartbeat_failure()
            logger.exception("Unable to renew worker lease")
            return


while running:
    job = queue.claim(lease_minutes=lease_minutes)
    if not job:
        time.sleep(2)
        continue

    context_tokens = set_log_context(job_id=str(job["id"]), workflow_id=str(job.get("thread_id", "")) or None)
    job_started = time.perf_counter()
    stop_heartbeat = threading.Event()
    lease_lost = threading.Event()
    heartbeat = threading.Thread(
        target=maintain_lease,
        args=(job["id"], job["lease_token"], stop_heartbeat, lease_lost),
        name=f"job-lease-{job['id']}",
        daemon=True,
    )
    heartbeat.start()
    terminal_status = "interrupted"

    try:
        service.execute_job(job)
        stop_heartbeat.set()
        heartbeat.join(timeout=heartbeat_interval_seconds + 5)
        if lease_lost.is_set():
            logger.error("Job finished after losing its lease; manual reconciliation required")
            continue
        queue.complete(job["id"], lease_token=job["lease_token"])
        terminal_status = "completed"
    except Exception as exc:
        stop_heartbeat.set()
        heartbeat.join(timeout=heartbeat_interval_seconds + 5)
        logger.error("Workflow job failed: %s\n%s", exc, traceback.format_exc())
        if lease_lost.is_set() or isinstance(exc, LeaseLostError):
            logger.error("Worker no longer owns job; leaving it for interruption/reconciliation")
            continue
        service.fail_job(job, str(exc))
        try:
            queue.fail(job["id"], str(exc), retry=False, lease_token=job["lease_token"])
            terminal_status = "failed"
        except LeaseLostError:
            logger.error("Lease changed while recording failure")
    finally:
        if not lease_lost.is_set():
            record_worker_job(terminal_status, time.perf_counter() - job_started)
        reset_log_context(context_tokens)

scheduler_thread.join(timeout=5)
logger.info("Workflow worker stopped")
