from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone

from config import get_settings
from telemetry import job_id_var, request_id_var, workflow_id_var

_SECRET_PATTERNS = (
    (re.compile(r"(?i)(bearer\\s+)[A-Za-z0-9._~+/=-]+"), r"\\1[REDACTED]"),
    (re.compile(r"(?i)(password|client_secret|api[_-]?key|access_token)(\\s*[=:]\\s*)[^\\s,;]+"), r"\\1\\2[REDACTED]"),
    (re.compile(r"(?i)(postgres(?:ql)?://[^:/\\s]+:)[^@\\s]+(@)"), r"\\1[REDACTED]\\2"),
)


def _redact(value: str) -> str:
    for pattern, replacement in _SECRET_PATTERNS:
        value = pattern.sub(replacement, value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
            "message": _redact(record.getMessage()),
            "request_id": request_id_var.get(),
            "workflow_id": workflow_id_var.get(),
            "job_id": job_id_var.get(),
        }
        if record.exc_info:
            payload["exception"] = _redact(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def build_logger() -> logging.Logger:
    settings = get_settings()
    logger = logging.getLogger("aks_upgrade_agent")
    if logger.handlers:
        return logger
    logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = build_logger()
