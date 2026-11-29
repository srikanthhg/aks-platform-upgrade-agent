from types import SimpleNamespace

import pytest

from agents.supervisor import SupervisorAgent


def test_supervisor_blocks_when_deterministic_validation_fails(monkeypatch):
    monkeypatch.setattr("agents.supervisor.get_settings", lambda: SimpleNamespace(ai_enabled=True))
    result = SupervisorAgent().assess({"validation": {"status": "FAIL"}})
    assert result["decision"] == "STOP"
    assert result["status"] == "BLOCKED"


def test_supervisor_falls_back_to_deterministic_gates_when_ai_disabled(monkeypatch):
    monkeypatch.setattr("agents.supervisor.get_settings", lambda: SimpleNamespace(ai_enabled=False))
    result = SupervisorAgent().assess({"validation": {"status": "PASS"}})
    assert result["decision"] == "CONTINUE"
    assert result["status"] == "DISABLED"
    assert result["advisory_only"] is True


def test_supervisor_uses_model_and_filters_delegated_agents(monkeypatch):
    from agents import supervisor

    monkeypatch.setattr(
        supervisor,
        "get_settings",
        lambda: SimpleNamespace(
            ai_enabled=True,
            azure_openai_endpoint="https://example.openai.azure.com/",
            azure_openai_api_version="2024-10-21",
            azure_openai_api_key="test-key",
            azure_openai_deployment="test-deployment",
        ),
    )

    class FakeResponse:
        choices = [SimpleNamespace(message=SimpleNamespace(content='{"decision":"CONTINUE","rationale":"Checks are acceptable","delegated_agents":["reporting","not_a_tool","approval"]}'))]

    class FakeCompletions:
        @staticmethod
        def create(**kwargs):
            assert kwargs["model"] == "test-deployment"
            assert kwargs["response_format"] == {"type": "json_object"}
            return FakeResponse()

    class FakeClient:
        def __init__(self, **kwargs):
            assert kwargs["api_key"] == "test-key"
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr("openai.AzureOpenAI", FakeClient)
    result = SupervisorAgent().assess({"validation": {"status": "PASS"}})
    assert result["decision"] == "CONTINUE"
    assert result["delegated_agents"] == ["reporting", "approval"]
    assert result["advisory_only"] is True


def test_supervisor_rejects_invalid_model_decision(monkeypatch):
    from agents import supervisor

    monkeypatch.setattr(
        supervisor,
        "get_settings",
        lambda: SimpleNamespace(
            ai_enabled=True,
            azure_openai_endpoint="https://example.openai.azure.com/",
            azure_openai_api_version="2024-10-21",
            azure_openai_api_key="test-key",
            azure_openai_deployment="test-deployment",
        ),
    )

    class FakeResponse:
        choices = [SimpleNamespace(message=SimpleNamespace(content='{"decision":"EXECUTE"}'))]

    class FakeCompletions:
        @staticmethod
        def create(**kwargs):
            return FakeResponse()

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr("openai.AzureOpenAI", FakeClient)
    with pytest.raises(ValueError, match="invalid decision"):
        SupervisorAgent().assess({"validation": {"status": "PASS"}})
