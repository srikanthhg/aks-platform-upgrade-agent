from types import SimpleNamespace
import sys

import pytest

import database


def test_managed_identity_uses_password_callback_for_new_connections(monkeypatch):
    captured = {}

    def fake_connect(**kwargs):
        captured.update(kwargs)
        return object()

    settings = SimpleNamespace(
        postgres_auth_mode="managed_identity",
        postgres_host="db.postgres.database.azure.com",
        postgres_port=5432,
        postgres_db="agent",
        postgres_user="aks-agent-mi",
        postgres_sslmode="require",
        postgres_password=None,
        database_url=None,
    )
    monkeypatch.setattr(database, "get_settings", lambda: settings)
    monkeypatch.setattr(database, "_managed_identity_token", lambda: "fresh-access-token")
    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=fake_connect))

    database.connect_db()

    assert callable(captured["password"])
    assert captured["password"]() == "fresh-access-token"
    assert captured["host"] == "db.postgres.database.azure.com"
    assert captured["sslmode"] == "require"


def test_password_mode_uses_configured_password(monkeypatch):
    captured = {}

    def fake_connect(**kwargs):
        captured.update(kwargs)
        return object()

    settings = SimpleNamespace(
        postgres_auth_mode="password",
        postgres_host="db.postgres.database.azure.com",
        postgres_port=5432,
        postgres_db="agent",
        postgres_user="aks-agent",
        postgres_sslmode="require",
        postgres_password="db-password",
        database_url=None,
    )
    monkeypatch.setattr(database, "get_settings", lambda: settings)
    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=fake_connect))

    database.connect_db()

    assert captured["password"] == "db-password"


def test_managed_identity_rejects_legacy_password_url(monkeypatch):
    settings = SimpleNamespace(postgres_auth_mode="managed_identity")
    monkeypatch.setattr(database, "get_settings", lambda: settings)

    with pytest.raises(ValueError, match="Do not pass DATABASE_URL"):
        database.connect_db("postgresql://user:password@host/db")
