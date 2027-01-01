from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_environment: Literal["development", "test", "staging", "production"] = "development"
    auth_mode: Literal["api_key", "entra_id"] = "api_key"
    app_api_key: str | None = None
    entra_tenant_id: str | None = None
    entra_audience: str | None = None
    entra_required_role: str = "AKS.Upgrade.Operator"
    cors_allowed_origins: str = "http://localhost:5173"

    # PostgreSQL supports either a password or an Entra access token obtained
    # through the Container App's managed identity. DATABASE_URL remains a
    # backward-compatible password-authentication fallback.
    database_url: str | None = None
    postgres_auth_mode: Literal["password", "managed_identity"] = "password"
    postgres_host: str | None = None
    postgres_port: int = 5432
    postgres_db: str | None = None
    postgres_user: str | None = None
    postgres_password: str | None = None
    postgres_sslmode: str = "require"

    log_level: str = "INFO"
    applicationinsights_connection_string: str | None = None
    azure_subscription_id: str | None = None
    azure_managed_identity_client_id: str | None = None
    azure_auth_mode: Literal["existing", "managed_identity"] = "existing"

    azure_openai_endpoint: str | None = None
    azure_openai_deployment: str | None = None
    azure_openai_api_version: str = "2024-10-21"
    # auto preserves the existing behavior: use a configured key, otherwise MI.
    azure_openai_auth_mode: Literal["auto", "managed_identity", "api_key"] = "auto"
    azure_openai_api_key: str | None = None
    ai_advisor_enabled: bool = True

    allow_real_upgrades: bool = False
    # Comma-separated exact-match allowlists. Empty means that dimension is unrestricted.
    allowed_subscription_ids: str = ""
    allowed_resource_groups: str = ""
    allowed_cluster_names: str = ""
    default_dry_run: bool = True
    teams_webhook_url: str | None = None
    teams_notifications_enabled: bool = False
    reports_directory: Path = Path("/tmp/aks-agent/reports")
    kubeconfig_directory: Path = Path("/tmp/aks-agent/kubeconfigs")
    approval_ttl_minutes: int = Field(default=30, ge=1, le=240)
    cluster_lock_ttl_minutes: int = Field(default=360, ge=30, le=1440)
    command_timeout_seconds: int = Field(default=300, ge=10, le=3600)
    upgrade_timeout_seconds: int = Field(default=7200, ge=300, le=21600)

    @model_validator(mode="after")
    def configure_database(self):
        # Empty values from .env are treated as unset.
        if not self.database_url:
            self.database_url = None

        identity_parts = {
            "POSTGRES_HOST": self.postgres_host,
            "POSTGRES_DB": self.postgres_db,
            "POSTGRES_USER": self.postgres_user,
        }
        supplied = [name for name, value in identity_parts.items() if value]

        if self.postgres_auth_mode == "managed_identity":
            if self.database_url:
                raise ValueError(
                    "DATABASE_URL cannot be used with POSTGRES_AUTH_MODE=managed_identity; "
                    "configure POSTGRES_HOST, POSTGRES_DB and POSTGRES_USER"
                )
            if len(supplied) != len(identity_parts):
                missing = [name for name, value in identity_parts.items() if not value]
                raise ValueError(
                    "POSTGRES_AUTH_MODE=managed_identity requires "
                    + ", ".join(missing or identity_parts.keys())
                )
            self.database_url = None
        elif supplied and len(supplied) != len(identity_parts):
            missing = [name for name, value in identity_parts.items() if not value]
            raise ValueError(f"PostgreSQL configuration is incomplete; missing: {', '.join(missing)}")

        if len(supplied) == len(identity_parts):
            if not self.postgres_host or "://" in self.postgres_host or "/" in self.postgres_host:
                raise ValueError("POSTGRES_HOST must be a hostname only")
            if not 1 <= self.postgres_port <= 65535:
                raise ValueError("POSTGRES_PORT must be between 1 and 65535")
            if self.postgres_auth_mode == "password":
                if not self.postgres_password:
                    raise ValueError("POSTGRES_PASSWORD is required when POSTGRES_AUTH_MODE=password")
                user = quote(self.postgres_user or "", safe="")
                password = quote(self.postgres_password, safe="")
                database = quote(self.postgres_db or "", safe="")
                sslmode = quote(self.postgres_sslmode, safe="")
                self.database_url = (
                    f"postgresql://{user}:{password}@{self.postgres_host}:"
                    f"{self.postgres_port}/{database}?sslmode={sslmode}"
                )

        elif not self.database_url and self.postgres_auth_mode == "password":
            if self.app_environment == "production":
                raise ValueError(
                    "Production requires POSTGRES_HOST, POSTGRES_DB, POSTGRES_USER and "
                    "POSTGRES_PASSWORD, or a legacy DATABASE_URL"
                )
            self.database_url = "postgresql://postgres:postgres@localhost:5432/aks_upgrade_agent"

        if self.azure_openai_auth_mode == "api_key" and not self.azure_openai_api_key:
            raise ValueError("AZURE_OPENAI_API_KEY is required when AZURE_OPENAI_AUTH_MODE=api_key")

        minimum_lock_minutes = max(
            self.approval_ttl_minutes,
            (self.upgrade_timeout_seconds + 59) // 60 + 30,
        )
        if self.cluster_lock_ttl_minutes < minimum_lock_minutes:
            raise ValueError(
                "CLUSTER_LOCK_TTL_MINUTES must be at least "
                f"{minimum_lock_minutes} minutes to cover approval and the maximum upgrade timeout"
            )

        if self.app_environment == "production":
            if self.auth_mode != "entra_id":
                raise ValueError("Production requires AUTH_MODE=entra_id")
            if not self.entra_tenant_id or not self.entra_audience:
                raise ValueError("ENTRA_TENANT_ID and ENTRA_AUDIENCE are required")
            if self.postgres_auth_mode == "managed_identity" and not self.postgres_host:
                raise ValueError("Production Managed Identity requires POSTGRES_HOST, POSTGRES_DB and POSTGRES_USER")
            if self.postgres_auth_mode == "password" and not self.postgres_host and not self.database_url:
                raise ValueError("Production requires PostgreSQL connection settings")
        return self

    @property
    def ai_enabled(self) -> bool:
        return self.ai_advisor_enabled and bool(self.azure_openai_endpoint and self.azure_openai_deployment)

    @property
    def cors_origins(self) -> list[str]:
        return [x.strip() for x in self.cors_allowed_origins.split(",") if x.strip()]

    def ensure_directories(self):
        self.reports_directory.mkdir(parents=True, exist_ok=True)
        self.kubeconfig_directory.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings():
    settings = Settings()
    settings.ensure_directories()
    return settings
