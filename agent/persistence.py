"""Checkpointer and long-term store: Postgres when DATABASE_URL says so, else SQLite."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path


@asynccontextmanager
async def persistence():
    url = os.getenv("DATABASE_URL", "")
    if url.startswith("postgres"):
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        from langgraph.store.postgres.aio import AsyncPostgresStore

        dsn = url.replace("postgresql+psycopg", "postgresql")
        async with AsyncPostgresSaver.from_conn_string(dsn) as saver, \
                AsyncPostgresStore.from_conn_string(dsn) as store:
            await saver.setup()
            await store.setup()
            yield saver, store
        return
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
    from langgraph.store.sqlite.aio import AsyncSqliteStore

    folder = Path(os.getenv("STATE_DIR", "logs"))
    folder.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteSaver.from_conn_string(str(folder / "checkpoints.db")) as saver, \
            AsyncSqliteStore.from_conn_string(str(folder / "memory.db")) as store:
        await saver.setup()
        await store.setup()
        yield saver, store
