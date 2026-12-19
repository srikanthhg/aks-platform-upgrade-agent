from types import SimpleNamespace
import sys

import azure_auth


def test_openai_api_key_mode_uses_api_key():
    settings = SimpleNamespace(
        azure_openai_auth_mode="api_key",
        azure_openai_api_key="local-test-key",
    )
    assert azure_auth.azure_openai_auth_kwargs(settings) == {"api_key": "local-test-key"}


def test_openai_managed_identity_mode_uses_bearer_token_provider(monkeypatch):
    credential = object()
    monkeypatch.setattr(azure_auth, "get_azure_credential", lambda: credential)

    def provider(received_credential, scope):
        assert received_credential is credential
        assert scope == "https://cognitiveservices.azure.com/.default"
        return "token-provider"

    monkeypatch.setitem(
        sys.modules,
        "azure.identity",
        SimpleNamespace(get_bearer_token_provider=provider),
    )
    settings = SimpleNamespace(
        azure_openai_auth_mode="managed_identity",
        azure_openai_api_key=None,
    )

    assert azure_auth.azure_openai_auth_kwargs(settings) == {
        "azure_ad_token_provider": "token-provider"
    }


def test_openai_auto_mode_prefers_key_when_present():
    settings = SimpleNamespace(
        azure_openai_auth_mode="auto",
        azure_openai_api_key="local-test-key",
    )
    assert azure_auth.azure_openai_auth_kwargs(settings) == {"api_key": "local-test-key"}
