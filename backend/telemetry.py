from __future__ import annotations

import logging
import re
from contextvars import ContextVar
from typing import Any

from opentelemetry import metrics, trace

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
workflow_id_var: ContextVar[str | None] = ContextVar("workflow_id", default=None)
job_id_var: ContextVar[str | None] = ContextVar("job_id", default=None)

_meter = metrics.get_meter("aks-platform-upgrade-agent")
_http_requests = _meter.create_counter("aks_agent.http.requests", description="HTTP requests handled by the API")
_http_duration = _meter.create_histogram("aks_agent.http.duration", unit="s", description="HTTP request duration")
_worker_jobs = _meter.create_counter("aks_agent.worker.jobs", description="Workflow jobs completed by workers")
_worker_duration = _meter.create_histogram("aks_agent.worker.duration", unit="s", description="Workflow job execution duration")
_worker_heartbeat_failures = _meter.create_counter(
    "aks_agent.worker.heartbeat_failures", description="Worker lease heartbeat failures"
)
_telemetry_initialized = False


def initialize_telemetry(connection_string: str | None, component: str) -> bool:
    """Enable Azure Monitor OpenTelemetry export when explicitly configured.

    Local/test environments remain dependency-light and continue to emit JSON
    logs without requiring an Azure Monitor connection string.
    """
    global _telemetry_initialized
    if not connection_string or _telemetry_initialized:
        return _telemetry_initialized
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(
            connection_string=connection_string,
            logger_name="aks_upgrade_agent",
            resource=__import__("opentelemetry.sdk.resources", fromlist=["Resource"]).Resource.create({"service.name": "aks-platform-upgrade-agent", "service.namespace": "aks-upgrade"}),
        )
        _telemetry_initialized = True
        logging.getLogger("aks_upgrade_agent").info("Azure Monitor OpenTelemetry enabled for %s", component)
        return True
    except Exception:
        # Telemetry must never prevent the API/worker from starting.
        logging.getLogger("aks_upgrade_agent").exception("Azure Monitor OpenTelemetry initialization failed")
        return False


def set_log_context(*, request_id: str | None = None, workflow_id: str | None = None, job_id: str | None = None):
    tokens = []
    if request_id is not None:
        tokens.append((request_id_var, request_id_var.set(request_id)))
    if workflow_id is not None:
        tokens.append((workflow_id_var, workflow_id_var.set(workflow_id)))
    if job_id is not None:
        tokens.append((job_id_var, job_id_var.set(job_id)))
    return tokens


def reset_log_context(tokens: list[tuple[ContextVar, Any]]) -> None:
    for variable, token in reversed(tokens):
        variable.reset(token)


def record_http_request(method: str, route: str, status_code: int, duration_seconds: float) -> None:
    attributes = {"http.request.method": method, "http.route": route, "http.response.status_code": status_code}
    _http_requests.add(1, attributes)
    _http_duration.record(max(0.0, duration_seconds), attributes)


def record_worker_job(status: str, duration_seconds: float) -> None:
    attributes = {"job.status": status}
    _worker_jobs.add(1, attributes)
    _worker_duration.record(max(0.0, duration_seconds), attributes)


def record_heartbeat_failure() -> None:
    _worker_heartbeat_failures.add(1)


def current_trace_id() -> str | None:
    span_context = trace.get_current_span().get_span_context()
    if span_context.is_valid:
        return format(span_context.trace_id, "032x")
    return None
