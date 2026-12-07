import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from agent.marketplace_port import MarketplaceUnavailable
from apps.api import db, service
from apps.api.auth.security import current_user
from apps.api.schemas.models import Decision, JobCard, JobDetail, Paragraph, Status
from worker.queue import enqueue

router = APIRouter(prefix="/api", tags=["jobs"])


def card(row: dict) -> JobCard:
    d = json.loads(row["data"])
    job = d["job"]
    return JobCard(
        job_id=row["job_id"], title=job["title"], status=row["status"], budget=job.get("budget"),
        action=d.get("decision", {}).get("action", ""),
        fit=d.get("fit_report", {}).get("score"), risk=d.get("risk_report", {}).get("score"),
        flags=d.get("risk_report", {}).get("flags", []),
        price=d.get("price_quote", {}).get("amount"),
        connects=job.get("connects_cost"), pipeline=d.get("pipeline", ""))


def _get(user, job_id) -> dict:
    row = db.one(db.jobs, user_id=user["id"], job_id=job_id)
    if not row:
        raise HTTPException(404, "no such job")
    return row


@router.get("/jobs", response_model=list[JobCard])
def inbox(user=Depends(current_user)):
    cards = [card(r) for r in db.many(db.jobs, user_id=user["id"])]
    order = {"awaiting_approval": 0, "drafting": 1, "analysing": 1, "new": 2}
    return sorted(cards, key=lambda c: (order.get(c.status, 3), -(c.fit or 0)))


@router.post("/jobs/scan", response_model=Status)
async def scan(background: BackgroundTasks, user=Depends(current_user)):
    try:
        found = await service.scan(user)
    except MarketplaceUnavailable:
        raise HTTPException(503, "marketplace unavailable; queued work will resume") from None
    await enqueue(background, user["id"])
    return Status(status=f"{len(found)} new jobs queued")


@router.get("/jobs/{job_id}", response_model=JobDetail)
def detail(job_id: str, user=Depends(current_user)):
    row = _get(user, job_id)
    return JobDetail(job_id=job_id, status=row["status"], data=json.loads(row["data"]))


@router.post("/jobs/{job_id}/skip", response_model=Status)
def skip(job_id: str, user=Depends(current_user)):
    row = _get(user, job_id)
    if row["status"] in ("submitted", "analysing"):
        raise HTTPException(409, "this job cannot be skipped now")
    db.save_job(user["id"], job_id, "skipped", json.loads(row["data"]))
    return Status(status="skipped")


@router.post("/jobs/{job_id}/decision", response_model=Status, tags=["approvals"])
async def decision(job_id: str, body: Decision, user=Depends(current_user)):
    _get(user, job_id)
    if body.action == "edit" and len(body.cover_letter) < 50:
        raise HTTPException(422, "the edited letter is too short")
    try:
        return Status(status=await service.decide(user, job_id, body.model_dump()))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/jobs/{job_id}/paragraphs/{index}", response_model=Paragraph, tags=["proposals"])
async def regenerate(job_id: str, index: int, user=Depends(current_user)):
    row = _get(user, job_id)
    paragraphs = json.loads(row["data"]).get("draft", {}).get("cover_letter", "").split("\n\n")
    if not 0 <= index < len(paragraphs):
        raise HTTPException(404, "no such paragraph")
    return Paragraph(text=await service.regenerate_paragraph(user, job_id, index))
