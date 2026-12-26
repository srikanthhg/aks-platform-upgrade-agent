from __future__ import annotations

from database import connect_db
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


class _AuthConnection(Connection):
    """Open pool connections through connect_db so tokens are always fresh."""

    @classmethod
    def connect(cls, conninfo: str = "", **kwargs):
        return connect_db(**kwargs)


_pool = ConnectionPool(
    connection_class=_AuthConnection,
    kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
    min_size=1,
    max_size=4,
    check=ConnectionPool.check_connection,
    open=True,
)
checkpointer = PostgresSaver(_pool)
checkpointer.setup()
