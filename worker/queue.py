"""Long runs never block a request: Arq on Redis if configured, else a background task."""
from __future__ import annotations

import os

from apps.api import db, service


async def run_user_queue(ctx, user_id: str) -> int:
    user = db.one(db.users, id=user_id)
    return await service.process_queue(user) if user else 0


async def enqueue(background, user_id: str) -> None:
    url = os.getenv("REDIS_URL")
    if url:
        from arq import create_pool
        from arq.connections import RedisSettings

        pool = await create_pool(RedisSettings.from_dsn(url))
        await pool.enqueue_job("run_user_queue", user_id)
        await pool.aclose()
    else:
        background.add_task(run_user_queue, None, user_id)
