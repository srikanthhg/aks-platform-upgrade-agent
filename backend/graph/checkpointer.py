from __future__ import annotations
from database import connect_db
from langgraph.checkpoint.postgres import PostgresSaver
from config import get_settings
_settings=get_settings()
_connection=connect_db(autocommit=True, prepare_threshold=0)
checkpointer=PostgresSaver(_connection)
checkpointer.setup()
