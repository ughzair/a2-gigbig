"""Marketplace MCP server: the only door to the marketplace (GigSim or Upwork)."""
from __future__ import annotations

import csv
import hmac
import json
import statistics
from functools import lru_cache
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from agent.settings import ROOT, config
from mcp_servers.common import RateLimiter, approval_token, audit, serve

mcp = FastMCP("gigbid-marketplace", stateless_http=True)
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)
SPEND = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True)
DRAFT = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True)

Account = Annotated[str, Field(min_length=3, max_length=80, description="persona:user")]
Key = Annotated[str, Field(min_length=8, max_length=120, description="idempotency key")]
Trace = Annotated[str, Field(max_length=64)]

_adapter = None
_limiter = RateLimiter(config()["marketplace"]["max_requests_per_minute"] * 10)


def adapter():
    global _adapter
    if _adapter is None:
        if config()["marketplace"]["mode"] == "upwork":
            from mcp_servers.marketplace.adapters.upwork_live import UpworkAdapter

            _adapter = UpworkAdapter()
        else:
            from mcp_servers.marketplace.adapters.gigsim import GigSimAdapter

            _adapter = GigSimAdapter()
    return _adapter


class Jobs(BaseModel):
    jobs: list[dict[str, Any]]


class Threads(BaseModel):
    threads: list[dict[str, Any]]


class Proposals(BaseModel):
    proposals: list[dict[str, Any]]


class Balance(BaseModel):
    connects: int
    spent: int


class SkillStat(BaseModel):
    median_hourly: float
    samples: int


class MarketStats(BaseModel):
    skills: dict[str, SkillStat]


class DraftResult(BaseModel):
    dry_run: bool
    would_send: dict[str, Any]
    connects_cost: int


class WriteResult(BaseModel):
    dry_run: bool
    would_send: dict[str, Any]
    connects_cost: int
    id: str = ""
    replayed: bool = False


@mcp.tool(annotations=READ)
async def search_jobs(account_id: Account, query: str = "",
                      limit: Annotated[int, Field(ge=1, le=50)] = 20) -> Jobs:
    """Search open jobs for this account. Use for discovery; returns full job posts."""
    _limiter.check(account_id)
    return Jobs(jobs=await adapter().search_jobs(account_id, query, limit))


@mcp.tool(annotations=READ)
async def get_job(job_id: str) -> dict[str, Any]:
    """Get one job post by id."""
    return await adapter().get_job(job_id)


@mcp.tool(annotations=READ)
async def get_client_history(client_id: str) -> dict[str, Any]:
    """Get a client's payment verification, hire count, spend and rating."""
    return await adapter().get_client_history(client_id)


@mcp.tool(annotations=READ)
async def get_connects_balance(account_id: Account) -> Balance:
    """Get remaining and spent Connects."""
    row = await adapter().get_connects_balance(account_id)
    return Balance(connects=row["connects"], spent=row["spent"])


@mcp.tool(annotations=READ)
async def list_messages(account_id: Account) -> Threads:
    """List client conversation threads."""
    _limiter.check(account_id)
    return Threads(threads=await adapter().list_messages(account_id))


@mcp.tool(annotations=READ)
async def list_proposals(account_id: Account) -> Proposals:
    """List submitted proposals with their current status."""
    return Proposals(proposals=await adapter().list_proposals(account_id))


@lru_cache
def _history() -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    with open(ROOT / "gigsim" / "data" / "history.csv", newline="") as f:
        for row in csv.DictReader(f):
            out.setdefault(row["skill"], []).append(float(row["price"]) / float(row["hours"]))
    return out


@mcp.tool(annotations=READ)
async def get_market_stats(skills: list[str]) -> MarketStats:
    """Median hourly price per skill from historical jobs. Use before pricing a bid."""
    data = _history()
    return MarketStats(skills={
        s: SkillStat(median_hourly=round(statistics.median(data[s]), 1), samples=len(data[s]))
        for s in skills if s in data})


def _content(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True)


def _require_approval(account: str, action: str, payload: dict, token: str) -> None:
    if not hmac.compare_digest(token, approval_token(account, action, _content(payload))):
        raise ValueError("not approved: this exact payload has no valid human approval")


@mcp.tool(annotations=DRAFT)
async def create_proposal_draft(
    account_id: Account, job_id: str,
    cover_letter: Annotated[str, Field(min_length=50, max_length=5000)],
    price: Annotated[float, Field(gt=0, le=100000)],
    connects: Annotated[int, Field(ge=0, le=64)],
    idempotency_key: Key,
    screening_answers: Annotated[list[str], Field(max_length=10)] = [],
    trace_id: Trace = "",
) -> DraftResult:
    """Preview a proposal without sending it. Returns exactly what would be sent and its cost."""
    payload = {"account": account_id, "job_id": job_id, "cover_letter": cover_letter,
               "price": price, "connects": connects, "screening_answers": screening_answers}
    audit(account_id, "create_proposal_draft", payload, "preview", trace_id)
    return DraftResult(dry_run=True, would_send=payload, connects_cost=connects)


@mcp.tool(annotations=SPEND)
async def submit_proposal(
    account_id: Account, job_id: str,
    cover_letter: Annotated[str, Field(min_length=50, max_length=5000)],
    price: Annotated[float, Field(gt=0, le=100000)],
    connects: Annotated[int, Field(ge=0, le=64)],
    idempotency_key: Key,
    screening_answers: Annotated[list[str], Field(max_length=10)] = [],
    approval: str = "", dry_run: bool = False, trace_id: Trace = "",
) -> WriteResult:
    """Submit an approved proposal. Spends Connects. Needs a human approval token."""
    payload = {"account": account_id, "job_id": job_id, "cover_letter": cover_letter,
               "price": price, "connects": connects, "screening_answers": screening_answers}
    if dry_run:
        return WriteResult(dry_run=True, would_send=payload, connects_cost=connects)
    try:
        _require_approval(account_id, "submit_proposal", payload, approval)
        row = await adapter().submit_proposal(payload, idempotency_key)
    except Exception as exc:
        audit(account_id, "submit_proposal", payload, f"error: {exc}", trace_id)
        raise
    audit(account_id, "submit_proposal", payload, row["proposal_id"], trace_id)
    return WriteResult(dry_run=False, would_send=payload, connects_cost=connects,
                       id=row["proposal_id"], replayed=row.get("replayed", False))


@mcp.tool(annotations=SPEND)
async def send_message(
    account_id: Account, proposal_id: str,
    text: Annotated[str, Field(min_length=1, max_length=3000)], idempotency_key: Key,
    approval: str = "", dry_run: bool = False, trace_id: Trace = "",
) -> WriteResult:
    """Send an approved reply to a client. Needs a human approval token."""
    payload = {"account": account_id, "proposal_id": proposal_id, "text": text}
    if dry_run:
        return WriteResult(dry_run=True, would_send=payload, connects_cost=0)
    _require_approval(account_id, "send_message", payload, approval)
    row = await adapter().send_message(payload, idempotency_key)
    audit(account_id, "send_message", payload, row["message_id"], trace_id)
    return WriteResult(dry_run=False, would_send=payload, connects_cost=0,
                       id=row["message_id"], replayed=row.get("replayed", False))


def main() -> None:
    serve(mcp, 8102)


if __name__ == "__main__":
    main()
