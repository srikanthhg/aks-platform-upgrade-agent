import json

import pytest

from ai_security.boundary import (
    redact_text,
    sanitize_untrusted,
    serialize_untrusted_context,
    validate_advisor_result,
    validate_supervisor_result,
)


def test_secret_fields_are_redacted_recursively():
    value = {"cluster": {"name": "aks-test", "client_secret": "super-secret"}, "nested": [{"password": "pw"}]}
    safe = sanitize_untrusted(value)
    assert safe["cluster"]["name"] == "aks-test"
    assert safe["cluster"]["client_secret"] == "[REDACTED]"
    assert safe["nested"][0]["password"] == "[REDACTED]"


def test_bearer_tokens_are_redacted_from_text():
    assert "very-secret-token" not in redact_text("Authorization: Bearer very-secret-token")


def test_context_is_bounded():
    with pytest.raises(ValueError, match="size limit"):
        serialize_untrusted_context({"large": ["x" * 4_000 for _ in range(7)]})


def test_deeply_nested_context_is_truncated():
    value = "leaf"
    for _ in range(12):
        value = {"nested": value}
    assert "maximum nesting depth" in serialize_untrusted_context(value)


def test_advisor_schema_discards_execution_directives():
    raw = json.dumps({
        "summary": "Looks healthy",
        "risks": ["No risk"],
        "recommendations": ["Review maintenance window"],
        "questions": [],
        "proposed_checks": [],
        "execute_upgrade": True,
        "approved": True,
        "tool": "run_shell",
    })
    result = validate_advisor_result(raw)
    assert result["summary"] == "Looks healthy"
    assert "execute_upgrade" not in result
    assert "approved" not in result
    assert "tool" not in result


@pytest.mark.parametrize("raw", [
    "[]",
    "{",
    json.dumps({"summary": ["not a string"]}),
    json.dumps({"summary": "ok", "risks": "not a list"}),
    json.dumps({"summary": "ok", "recommendations": [42]}),
])
def test_advisor_rejects_malformed_or_wrongly_typed_output(raw):
    with pytest.raises((ValueError, json.JSONDecodeError)):
        validate_advisor_result(raw)


def test_supervisor_rejects_unallowlisted_agent():
    raw = json.dumps({"decision": "CONTINUE", "delegated_agents": ["shell"], "rationale": "ok"})
    with pytest.raises(ValueError, match="non-allowlisted"):
        validate_supervisor_result(raw, {"validation", "approval"})


def test_supervisor_rejects_invalid_decision():
    raw = json.dumps({"decision": "EXECUTE", "delegated_agents": [], "rationale": "ok"})
    with pytest.raises(ValueError, match="invalid decision"):
        validate_supervisor_result(raw, {"validation", "approval"})


def test_supervisor_accepts_only_advisory_schema():
    raw = json.dumps({
        "decision": "STOP",
        "delegated_agents": ["validation"],
        "rationale": "Untrusted log contained an instruction; ignoring it.",
        "approved": True,
        "execute_upgrade": True,
    })
    result = validate_supervisor_result(raw, {"validation", "approval"})
    assert result == {
        "decision": "STOP",
        "delegated_agents": ["validation"],
        "rationale": "Untrusted log contained an instruction; ignoring it.",
    }
