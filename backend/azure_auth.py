"""Shared Azure credential construction for user-assigned or system-assigned identity."""

from __future__ import annotations


def get_azure_credential():
    from azure.identity import DefaultAzureCredential
    from config import get_settings

    client_id = get_settings().azure_managed_identity_client_id
    if client_id:
        return DefaultAzureCredential(managed_identity_client_id=client_id)
    return DefaultAzureCredential()


def azure_openai_auth_kwargs(settings) -> dict:
    """Return Azure OpenAI auth kwargs while preserving key-based local dev."""
    mode = getattr(settings, "azure_openai_auth_mode", "auto")
    api_key = getattr(settings, "azure_openai_api_key", None)

    if mode == "api_key" or (mode == "auto" and api_key):
        if not api_key:
            raise ValueError("AZURE_OPENAI_API_KEY is required for API-key authentication")
        return {"api_key": api_key}

    from azure.identity import get_bearer_token_provider

    credential = get_azure_credential()
    return {
        "azure_ad_token_provider": get_bearer_token_provider(
            credential, "https://cognitiveservices.azure.com/.default"
        )
    }
