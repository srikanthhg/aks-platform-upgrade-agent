import json
import logging

from telemetry import (
    record_heartbeat_failure,
    record_http_request,
    record_worker_job,
    reset_log_context,
    set_log_context,
)
from tools.logger import JsonFormatter


def test_json_formatter_includes_correlation_context_and_redacts_secrets():
    tokens = set_log_context(request_id="req-123", workflow_id="workflow-456", job_id="42")
    try:
        record = logging.LogRecord(
            name="aks_upgrade_agent",
            level=logging.INFO,
            pathname=__file__,
            lineno=10,
            msg="Authorization Bearer abc.def.secret password=hunter2 "
                "postgresql://operator:supersecret@db.example:5432/app",
            args=(),
            exc_info=None,
        )
        payload = json.loads(JsonFormatter().format(record))
    finally:
        reset_log_context(tokens)

    assert payload["request_id"] == "req-123"
    assert payload["workflow_id"] == "workflow-456"
    assert payload["job_id"] == "42"
    assert "abc.def.secret" not in payload["message"]
    assert "hunter2" not in payload["message"]
    assert "supersecret" not in payload["message"]
    assert "[REDACTED]" in payload["message"]


def test_metrics_recorders_accept_low_cardinality_attributes():
    record_http_request("GET", "/health", 200, 0.012)
    record_worker_job("completed", 1.25)
    record_heartbeat_failure()
