"""Defensive handling for untrusted data crossing the LLM boundary.

These controls reduce accidental prompt injection and secret exposure. They are
not a substitute for a managed prompt-injection detector or deterministic policy.
"""
from __future__ import annotations

import json
import re
from typing import Any

MAX_CONTEXT_CHARS = 24_000
MAX_STRING_CHARS = 4_000
MAX_LIST_ITEMS = 100

_SECRET_KEY = re.compile(
    r"(password|passwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|"
    r"authorization|client[_-]?secret|connection[_-]?string|private[_-]?key)",
    re.IGNORECASE,
)
_PATTERNS = (
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._~+/=-]{12,}"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(api[_-]?key\s*[:=]\s*)[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(password\s*[:=]\s*)[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(client[_-]?secret\s*[:=]\s*)[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"), "[REDACTED PRIVATE KEY]"),
)


def redact_text(value: str) -> str:
    cleaned = value[:MAX_STRING_CHARS]
    for pattern, replacement in _PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def sanitize_untrusted(value: Any, *, key: str = "", depth: int = 0) -> Any:
    """Bound and redact untrusted provider/cluster/request data before LLM use."""
    if depth > 8:
        return "[TRUNCATED: maximum nesting depth]"
    if _SECRET_KEY.search(key):
        return "[REDACTED]"
    if isinstance(value, str):
        return redact_text(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, dict):
        return {
            str(k)[:128]: sanitize_untrusted(v, key=str(k), depth=depth + 1)
            for k, v in list(value.items())[:MAX_LIST_ITEMS]
        }
    if isinstance(value, (list, tuple)):
        return [sanitize_untrusted(item, depth=depth + 1) for item in list(value)[:MAX_LIST_ITEMS]]
    return redact_text(str(value))


def serialize_untrusted_context(value: Any) -> str:
    safe = sanitize_untrusted(value)
    serialized = json.dumps(safe, default=str, ensure_ascii=True)
    if len(serialized) > MAX_CONTEXT_CHARS:
        raise ValueError("AI context exceeded the configured size limit.")
    return serialized


def validate_advisor_result(raw: str) -> dict[str, Any]:
    """Accept only the expected advisory schema; never accept execution directives."""
    if len(raw) > 12_000:
        raise ValueError("AI advisor response exceeded the configured size limit.")
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("AI advisor response must be a JSON object.")
    summary = result.get("summary")
    if not isinstance(summary, str):
        raise ValueError("AI advisor summary must be a string.")
    validated: dict[str, Any] = {"summary": redact_text(summary)}
    for field in ("risks", "recommendations", "questions", "proposed_checks"):
        items = result.get(field, [])
        if not isinstance(items, list) or len(items) > 12:
            raise ValueError(f"AI advisor {field} must be a bounded array.")
        if any(not isinstance(item, str) for item in items):
            raise ValueError(f"AI advisor {field} entries must be strings.")
        validated[field] = [redact_text(item) for item in items]
    # Model output is deliberately reduced to an advisory schema. Unknown keys,
    # including execute/approve/tool directives, are discarded.
    return validated


def validate_supervisor_result(raw: str, allowed_agents: set[str]) -> dict[str, Any]:
    if len(raw) > 8_000:
        raise ValueError("Supervisor response exceeded the configured size limit.")
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("Supervisor response must be a JSON object.")
    decision = str(result.get("decision", "")).upper()
    if decision not in {"CONTINUE", "STOP"}:
        raise ValueError("Supervisor returned an invalid decision.")
    delegated = result.get("delegated_agents", [])
    if not isinstance(delegated, list) or len(delegated) > 6:
        raise ValueError("Supervisor delegated_agents must be a bounded array.")
    if any(not isinstance(item, str) or item not in allowed_agents for item in delegated):
        raise ValueError("Supervisor requested a non-allowlisted specialist.")
    rationale = result.get("rationale", "")
    if not isinstance(rationale, str):
        raise ValueError("Supervisor rationale must be a string.")
    return {
        "decision": decision,
        "delegated_agents": delegated,
        "rationale": redact_text(rationale),
    }
