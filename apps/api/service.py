"""Runs and resumes graphs. Used by the API and by the worker."""
from __future__ import annotations

import asyncio
import json
import time
import uuid

from langgraph.types import Command

from agent import llm
from agent.graphs.bid_graph import build_bid_graph
from agent.graphs.conversation_graph import build_conversation_graph
from agent.guardrails import mask
from agent.marketplace_port import MarketplaceUnavailable
from agent.mcp_client import ToolError, ToolGateway
from agent.memory import store as memory
from agent.nodes.scout import fingerprint, scout
from agent.persistence import persistence
from agent.settings import config
from apps.api import db

health = {"marketplace": "ok", "since": time.time()}
_locks: dict[str, asyncio.Lock] = {}


def user_settings(user: dict) -> dict:
    return json.loads(user["settings"])


def account(user: dict) -> str:
    return f"{user['persona']}:{user['id']}"


def portfolio_key(user: dict) -> str:
    return f"{user['persona']}@{user['id']}"


def thread_id(user_id: str, job_id: str) -> str:
    return f"{user_id}:{job_id}"


def _summary(job: dict, state: dict, previous: dict) -> dict:
    keep = ("job_spec", "risk_report", "fit_report", "decision", "price_quote", "draft",
            "evidence", "critique", "compliance", "preview", "outcome", "revisions", "tokens",
            "unsupported_before")
    return previous | {"job": job} | {k: state[k] for k in keep if k in state}


async def _drive(user_id: str, thread: str, trace_id: str, graph, payload, cfg) -> dict:
    """Stream node updates into the event table (the SSE endpoint tails it)."""
    started = time.perf_counter()
    async for chunk in graph.astream(payload, cfg, stream_mode="updates"):
        for node, update in chunk.items():
            if node == "__interrupt__":
                db.add_event(user_id, thread, trace_id, {"node": "approval",
                                                         "summary": "waiting for you"})
                continue
            for row in (update or {}).get("trace", []):
                db.add_event(user_id, thread, trace_id, mask(row) | {
                    "tokens": (update or {}).get("tokens", 0),
                    "elapsed": round(time.perf_counter() - started, 3)})
    return (await graph.aget_state(cfg)).values


async def run_job(user: dict, job: dict) -> str:
    uid, jid = user["id"], job["job_id"]
    thread, trace_id = thread_id(uid, jid), uuid.uuid4().hex[:16]
    async with _locks.setdefault(thread, asyncio.Lock()):
        existing = db.one(db.jobs, user_id=uid, job_id=jid)
        if existing and existing["status"] not in ("new", "queued", "dead_letter"):
            return existing["status"]  # idempotent: never analyse twice
        db.save_job(uid, jid, "analysing", {"job": job, "trace_id": trace_id}, fingerprint(job))
        used = len(llm.USAGE)
        started = time.perf_counter()
        profile = user_settings(user)["profile"]
        async with persistence() as (saver, store):
            graph = build_bid_graph(saver, store)
            cfg = {"configurable": {"thread_id": thread}, "metadata": {"trace_id": trace_id},
                   "recursion_limit": config()["budgets"]["max_graph_steps"]}
            try:
                state = await _drive(uid, thread, trace_id, graph, {
                    "user_id": uid, "persona": user["persona"], "profile": profile,
                    "trace_id": trace_id, "job": job}, cfg)
                status = state["status"]
                health["marketplace"] = "ok"
            except MarketplaceUnavailable as exc:
                health["marketplace"] = "unavailable"
                db.save_job(uid, jid, "queued", {"job": job, "error": str(exc)})
                return "queued"
            except Exception as exc:
                db.save_job(uid, jid, "dead_letter",
                            {"job": job, "error": mask(f"{type(exc).__name__}: {exc}")[:500]})
                return "dead_letter"
        data = _summary(job, state, {"trace_id": trace_id,
                                     "seconds": round(time.perf_counter() - started, 2),
                                     "llm_calls": llm.USAGE[used:]})
        # Only with auto_skip may a low-fit job leave the inbox by itself. Scams always do.
        risky = state.get("risk_report", {}).get("score", 0) >= config()["thresholds"][
            "maximum_risk_score"]
        if status == "skipped" and not risky and user_settings(user).get("autonomy") == "ask":
            status = "watch"
        db.save_job(uid, jid, status, data)
        return status


async def decide(user: dict, job_id: str, answer: dict) -> str:
    """Resume the interrupted thread with the human's decision."""
    uid = user["id"]
    thread = thread_id(uid, job_id)
    async with _locks.setdefault(thread, asyncio.Lock()):
        row = db.one(db.jobs, user_id=uid, job_id=job_id)
        if not row or row["status"] not in ("awaiting_approval", "submit_queued"):
            raise ValueError("nothing is waiting for approval on this job")
        data = json.loads(row["data"])
        async with persistence() as (saver, store):
            graph = build_bid_graph(saver, store)
            cfg = {"configurable": {"thread_id": thread}}
            snapshot = await graph.aget_state(cfg)
            payload = None if row["status"] == "submit_queued" else Command(resume=answer)
            if "submit" in snapshot.next:
                payload = None  # approved earlier; only the write is left
            try:
                state = await _drive(uid, thread, data["trace_id"], graph, payload, cfg)
                health["marketplace"] = "ok"
            except MarketplaceUnavailable:
                health["marketplace"] = "unavailable"
                db.save_job(uid, job_id, "submit_queued", data)
                return "submit_queued"
        status = state["status"]
        data = _summary(data["job"], state, data)
        if answer["action"] == "reject":
            data["reject_reason"] = answer.get("reason", "")
        db.save_job(uid, job_id, status, data)
        return status


async def regenerate_paragraph(user: dict, job_id: str, index: int) -> str:
    from agent.nodes import verifier, writer

    row = db.one(db.jobs, user_id=user["id"], job_id=job_id)
    data = json.loads(row["data"])
    paragraphs = data["draft"]["cover_letter"].split("\n\n")
    # Read the evidence again: an item deleted since drafting can no longer support a claim.
    tools, evidence = ToolGateway("api"), []
    for item in data["evidence"]:
        try:
            evidence.append(await tools.call("portfolio", "get_case_study", {
                "persona": portfolio_key(user), "id": item["id"]}))
        except ToolError:
            continue
    new = writer.rewrite_paragraph(data["job"], paragraphs[index], evidence)
    checked, _ = verifier.verify_draft(job_id, {"cover_letter": new}, evidence)
    return checked.cover_letter


async def scan(user: dict, limit: int = 8) -> list[str]:
    """Scout saved searches, queue new jobs, return their ids."""
    uid = user["id"]
    known = db.many(db.jobs, user_id=uid)
    seen = {r["job_id"] for r in known} | {r["fingerprint"] for r in known}
    try:
        fresh = await scout(ToolGateway("scout"), account(user),
                            user_settings(user).get("searches", [""]), seen)
        health["marketplace"] = "ok"
    except MarketplaceUnavailable:
        health["marketplace"] = "unavailable"
        raise
    for job in fresh[:limit]:
        db.save_job(uid, job["job_id"], "new", {"job": job}, fingerprint(job))
    return [j["job_id"] for j in fresh[:limit]]


async def process_queue(user: dict) -> int:
    """Work waiting jobs, including those queued while the marketplace was down."""
    done = 0
    for row in db.many(db.jobs, user_id=user["id"]):
        data = json.loads(row["data"])
        if row["status"] in ("new", "queued"):
            if await run_job(user, data["job"]) == "queued":
                break
            done += 1
        elif row["status"] == "submit_queued":
            await decide(user, row["job_id"], {"action": "approve"})
            done += 1
    return done


async def sync_events(user: dict) -> None:
    """Pull proposal status and client messages; draft replies; feed outcome memory."""
    uid = user["id"]
    tools = ToolGateway("api")
    try:
        proposals = (await tools.call("marketplace", "list_proposals",
                                      {"account_id": account(user)}))["proposals"]
        inbox = (await tools.call("marketplace", "list_messages",
                                  {"account_id": account(user)}))["threads"]
        health["marketplace"] = "ok"
    except MarketplaceUnavailable:
        health["marketplace"] = "unavailable"
        return
    async with persistence() as (saver, store):
        for p in proposals:
            row = db.one(db.jobs, user_id=uid, job_id=p["job_id"])
            if not row:
                continue
            data = json.loads(row["data"])
            data["pipeline"] = p["status"]
            db.save_job(uid, p["job_id"], row["status"], data)
            skills = data.get("job_spec", {}).get("required_skills") or ["general"]
            await memory.record_outcome(store, uid, skills[0], p["status"], p["cover_letter"],
                                        key=p["proposal_id"])
        graph = build_conversation_graph(saver, store)
        for t in inbox:
            last = t["messages"][-1]
            saved = db.one(db.threads, user_id=uid, proposal_id=t["proposal_id"])
            if last["from"] != "client" or (
                    saved and json.loads(saved["data"]).get("last_id") == last["id"]):
                continue
            row = db.one(db.jobs, user_id=uid, job_id=t["job_id"])
            job = json.loads(row["data"])["job"] if row else {"title": t["job_id"]}
            thread = f"{uid}:conv:{last['id']}"
            trace_id = uuid.uuid4().hex[:16]
            state = await _drive(uid, thread, trace_id, graph, {
                "user_id": uid, "persona": user["persona"], "trace_id": trace_id,
                "proposal_id": t["proposal_id"], "job": job, "messages": t["messages"]},
                {"configurable": {"thread_id": thread}})
            db.put(db.threads, {"user_id": uid, "proposal_id": t["proposal_id"]}, {
                "status": "awaiting_approval", "updated": time.time(), "data": json.dumps({
                    "last_id": last["id"], "thread": thread, "job_title": job.get("title"),
                    "messages": t["messages"], "intent": state["intent"],
                    "reply": state["reply"], "slots": state["slots"]})})


async def decide_message(user: dict, proposal_id: str, answer: dict) -> str:
    row = db.one(db.threads, user_id=user["id"], proposal_id=proposal_id)
    if not row or row["status"] != "awaiting_approval":
        raise ValueError("no reply is waiting for approval")
    data = json.loads(row["data"])
    async with persistence() as (saver, store):
        graph = build_conversation_graph(saver, store)
        cfg = {"configurable": {"thread_id": data["thread"]}}
        state = await _drive(user["id"], data["thread"], "", graph, Command(resume=answer), cfg)
    if state["status"] == "sent":
        data["messages"].append({"id": "sent", "from": "freelancer", "text": state["reply"]})
    db.put(db.threads, {"user_id": user["id"], "proposal_id": proposal_id},
           {"status": state["status"], "data": json.dumps(data), "updated": time.time()})
    return state["status"]
