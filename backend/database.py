"""PostgreSQL connection factory for password and Azure Managed Identity auth.

Psycopg accepts a password callback. A fresh Entra access token is therefore
requested whenever a new database connection authenticates.
"""
from __future__ import annotations

from functools import lru_cache

from config import get_settings

POSTGRES_TOKEN_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"


@lru_cache(maxsize=1)
def _managed_identity_credential():
    from azure.identity import DefaultAzureCredential

    client_id = get_settings().azure_managed_identity_client_id
    if client_id:
        return DefaultAzureCredential(managed_identity_client_id=client_id)
    return DefaultAzureCredential()


def _managed_identity_token() -> str:
    return _managed_identity_credential().get_token(POSTGRES_TOKEN_SCOPE).token


def connect_db(database_url: str | None = None, **kwargs):
    """Create a psycopg connection using the selected PostgreSQL auth mode.

    Explicit database_url is retained for existing password-mode callers and
    tests. New application code should omit it so configured auth is applied.
    """
    import psycopg

    settings = get_settings()
    if database_url:
        if settings.postgres_auth_mode == "managed_identity":
            raise ValueError("Do not pass DATABASE_URL when PostgreSQL Managed Identity is enabled")
        return psycopg.connect(database_url, **kwargs)

    if settings.postgres_host:
        if settings.postgres_auth_mode == "managed_identity":
            kwargs["password"] = _managed_identity_token()
        else:
            kwargs["password"] = settings.postgres_password
        return psycopg.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            dbname=settings.postgres_db,
            user=settings.postgres_user,
            sslmode=settings.postgres_sslmode,
            **kwargs,
        )

    if settings.database_url and settings.postgres_auth_mode == "password":
        return psycopg.connect(settings.database_url, **kwargs)

    raise RuntimeError("PostgreSQL is not configured. Set POSTGRES_* or DATABASE_URL.")
