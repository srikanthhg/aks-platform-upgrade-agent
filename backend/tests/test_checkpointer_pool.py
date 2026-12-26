"""Needs PostgreSQL: the pool must reconnect with a fresh token."""
import psycopg
from psycopg_pool import ConnectionPool

import database
from config import get_settings


def test_pool_reconnects_with_new_token_after_connections_drop(monkeypatch):
    from graph.checkpointer import _AuthConnection

    url = psycopg.conninfo.conninfo_to_dict(get_settings().database_url)
    settings = get_settings().model_copy(update={
        'database_url': None, 'postgres_auth_mode': 'managed_identity',
        'postgres_host': url['host'], 'postgres_port': int(url.get('port', 5432)),
        'postgres_db': url['dbname'], 'postgres_user': url['user'], 'postgres_sslmode': 'prefer',
    })
    tokens = []
    monkeypatch.setattr(database, 'get_settings', lambda: settings)
    monkeypatch.setattr(database, '_managed_identity_token', lambda: tokens.append(1) or url['password'])

    with ConnectionPool(connection_class=_AuthConnection, min_size=1, max_size=1,
                        check=ConnectionPool.check_connection, kwargs={'autocommit': True}) as pool:
        with pool.connection() as c:
            pid = c.execute('SELECT pg_backend_pid()').fetchone()[0]
        with psycopg.connect(get_settings().database_url, autocommit=True) as admin:
            admin.execute('SELECT pg_terminate_backend(%s)', (pid,))
        with pool.connection() as c:
            assert c.execute('SELECT pg_backend_pid()').fetchone()[0] != pid

    assert len(tokens) >= 2
