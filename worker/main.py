"""Arq worker with scheduled scouting. Run: arq worker.main.WorkerSettings"""
from __future__ import annotations

import os

from arq import cron
from arq.connections import RedisSettings

from agent.marketplace_port import MarketplaceUnavailable
from agent.settings import config
from apps.api import db, service
from worker.queue import run_user_queue


def interval() -> int:
    cfg = config()
    return cfg["scheduling"][f"{cfg['marketplace']['mode']}_interval_minutes"]


async def scheduled_scout(ctx) -> None:
    for user in db.many(db.users):
        if not service.user_settings(user).get("onboarded"):
            continue
        try:
            await service.scan(user)
        except MarketplaceUnavailable:
            continue  # jobs already queued are retried on the next tick
        await service.process_queue(user)
        await service.sync_events(user)


class WorkerSettings:
    functions = [run_user_queue]
    every = interval()
    cron_jobs = [cron(scheduled_scout, minute=set(range(0, 60, every)) if every < 60 else {0},
                      hour=None if every < 60 else set(range(0, 24, every // 60)))]
    redis_settings = RedisSettings.from_dsn(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
    max_jobs = 2
    job_timeout = 600
