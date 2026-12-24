from __future__ import annotations

from database import connect_db
from langgraph.checkpoint.postgres import PostgresSaver

# LangGraph keeps this connection open. Its initial connection uses the
# configured password or a fresh Entra token; PostgreSQL authenticates tokens
# when establishing the connection, not on every SQL statement.
_connection = connect_db(autocommit=True, prepare_threshold=0)
checkpointer = PostgresSaver(_connection)
checkpointer.setup()
