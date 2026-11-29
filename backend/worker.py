from __future__ import annotations

import signal
import threading
import time
import traceback

from config import get_settings
from services.job_queue import JobQueue
from services.scheduled_upgrades import ScheduledUpgradeService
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
scheduler = ScheduledUpgradeService(workflow_service=service)
logger.info('Workflow worker and scheduled-upgrade dispatcher started')


def dispatch_schedules():
    # Keep schedule polling independent of a long-running upgrade job.
    while running:
        try:
            scheduler.dispatch_one_due()
        except Exception:
            logger.error('Scheduled-upgrade dispatch failed\\n%s', traceback.format_exc())
        time.sleep(2)


scheduler_thread = threading.Thread(target=dispatch_schedules, name='schedule-dispatcher', daemon=True)
scheduler_thread.start()

while running:
    job = queue.claim(lease_minutes=max(30, settings.upgrade_timeout_seconds // 60 + 30))
    if not job:
        time.sleep(2)
        continue
    try:
        service.execute_job(job)
        queue.complete(job['id'])
    except Exception as exc:
        logger.error('Workflow job %s failed: %s\\n%s', job['id'], exc, traceback.format_exc())
        service.fail_job(job, str(exc))
        queue.fail(job['id'], str(exc), retry=False)

logger.info('Workflow worker stopped')
