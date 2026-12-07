"""Server-Sent Events bridge: tails the node events written from LangGraph's update stream."""
import asyncio
import json

from apps.api import db, service

DONE = ("submitted", "skipped", "watch", "rejected", "blocked", "awaiting_approval",
        "needs_attention", "dead_letter", "queued")


async def tail(user_id: str, job_id: str, timeout: float = 120):
    thread, seq = service.thread_id(user_id, job_id), 0
    for _ in range(int(timeout / 0.4)):
        for event in db.events_after(user_id, thread, seq):
            seq = event["seq"]
            yield f"data: {json.dumps(event)}\n\n"
        row = db.one(db.jobs, user_id=user_id, job_id=job_id)
        if row and row["status"] in DONE and not db.events_after(user_id, thread, seq):
            yield f"event: done\ndata: {json.dumps({'status': row['status']})}\n\n"
            return
        await asyncio.sleep(0.4)
