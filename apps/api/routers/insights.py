"""Messages, run events, memory and analytics."""
import json
import math
from collections import Counter, defaultdict

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse

from agent.memory import store as memory
from agent.persistence import persistence
from apps.api import db, service, streaming
from apps.api.auth.security import current_user
from apps.api.schemas.models import (Analytics, Event, Memory, MessageDecision, Status, Thread)

router = APIRouter(prefix="/api")


@router.get("/messages", response_model=list[Thread], tags=["messages"])
async def messages(user=Depends(current_user)):
    return [Thread(proposal_id=r["proposal_id"], status=r["status"], data=json.loads(r["data"]))
            for r in db.many(db.threads, user_id=user["id"])]


@router.post("/messages/{proposal_id}/decision", response_model=Status, tags=["approvals"])
async def message_decision(proposal_id: str, body: MessageDecision, user=Depends(current_user)):
    try:
        return Status(status=await service.decide_message(user, proposal_id, body.model_dump()))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/sync", response_model=Status, tags=["messages"])
async def sync(background: BackgroundTasks, user=Depends(current_user)):
    await service.process_queue(user)
    await service.sync_events(user)
    return Status(status=service.health["marketplace"])


@router.get("/runs/{job_id}", response_model=list[Event], tags=["runs"])
def run_events(job_id: str, user=Depends(current_user)):
    thread = service.thread_id(user["id"], job_id)
    return db.events_after(user["id"], thread)


@router.get("/runs/{job_id}/stream", tags=["runs"])
def run_stream(job_id: str, user=Depends(current_user)):
    return StreamingResponse(streaming.tail(user["id"], job_id), media_type="text/event-stream")


@router.get("/memory", response_model=Memory, tags=["memory"])
async def memory_view(user=Depends(current_user)):
    async with persistence() as (_, store):
        return Memory(style=await memory.style_rules(store, user["id"]),
                      outcomes=await memory.outcomes(store, user["id"]))


@router.delete("/memory/{kind}/{key}", response_model=Status, tags=["memory"])
async def memory_delete(kind: str, key: str, user=Depends(current_user)):
    if kind not in ("style", "outcomes"):
        raise HTTPException(404, "unknown memory kind")
    async with persistence() as (_, store):
        await memory.delete(store, user["id"], kind, key)
    return Status(status="deleted")


@router.get("/analytics", response_model=Analytics, tags=["analytics"])
def analytics(user=Depends(current_user)):
    rows = [(r["status"], json.loads(r["data"])) for r in db.many(db.jobs, user_id=user["id"])]
    funnel = Counter()
    categories: dict = defaultdict(lambda: {"sent": 0, "replied": 0, "hired": 0})
    spent, seconds, tokens, reasons = 0, [], [], Counter()
    for status, d in rows:
        funnel[status] += 1
        if status == "submitted":
            cat = (d.get("job_spec", {}).get("required_skills") or ["general"])[0]
            stage = d.get("pipeline", "submitted")
            categories[cat]["sent"] += 1
            categories[cat]["replied"] += stage in ("replied", "interview", "hired")
            categories[cat]["hired"] += stage == "hired"
            spent += d.get("price_quote", {}).get("connects", 0)
        if d.get("reject_reason"):
            reasons[d["reject_reason"]] += 1
        if "seconds" in d:
            seconds.append(d["seconds"])
            tokens.append(d.get("tokens", 0))
    seconds.sort()
    return Analytics(
        funnel=dict(funnel), by_category=[{"category": k, **v} for k, v in categories.items()],
        connects_spent=spent, jobs=len(rows),
        rejections=[{"reason": r, "count": n} for r, n in reasons.most_common(5)],
        p95_seconds=seconds[math.ceil(0.95 * len(seconds)) - 1] if seconds else 0,
        avg_tokens=sum(tokens) / len(tokens) if tokens else 0)
