"""PostgreSQL connection factory with password and Azure Managed Identity auth."""

from __future__ import annotations

from typing import Any

from config import get_settings


POSTGRES_TOKEN_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"


def _managed_identity_token() -> str:
    from azure.identity import DefaultAzureCredential

    settings = get_settings()
    credential_options: dict[str, Any] = {}
    if settings.azure_managed_identity_client_id:
        credential_options["managed_identity_client_id"] = settings.azure_managed_identity_client_id

    credential = DefaultAzureCredential(**credential_options)
    try:
        return credential.get_token(POSTGRES_TOKEN_SCOPE).token
    finally:
        credential.close()


def connect_db(database_url: str | None = None, **kwargs):
    """Open a psycopg connection using the configured database auth mode.

    Passing database_url explicitly preserves compatibility with callers/tests
    that inject a connection string. Otherwise separate POSTGRES_* settings are
    preferred, including passwordless Entra authentication.
    """
    import psycopg

    settings = get_settings()
    if database_url:
        return psycopg.connect(database_url, **kwargs)

    if settings.postgres_host:
        password = (
            _managed_identity_token()
            if settings.postgres_auth_mode == "managed_identity"
            else settings.postgres_password
        )
        return psycopg.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            dbname=settings.postgres_db,
            user=settings.postgres_user,
            password=password,
            sslmode=settings.postgres_sslmode,
            **kwargs,
        )

    if settings.database_url:
        return psycopg.connect(settings.database_url, **kwargs)

    raise RuntimeError("PostgreSQL is not configured. Set POSTGRES_* or DATABASE_URL.")
