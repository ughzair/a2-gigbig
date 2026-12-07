"""GigSim stand-in: REST marketplace with Connects, proposals, messages, rate limits and 5xx."""
from __future__ import annotations

import json
import os
import random
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from gigsim.client_model import message_for, react
from gigsim.taxonomy import PERSONAS

DATA = Path(__file__).parent / "data"
STATE = Path(os.getenv("GIGSIM_STATE", "logs/gigsim_state.json"))
RATE = int(os.getenv("GIGSIM_RATE_PER_MIN", "600"))
STREAM = {p: json.loads((DATA / f"stream_{p}.json").read_text()) for p in PERSONAS}
CLIENTS = {c["client_id"]: c for c in json.loads((DATA / "clients.json").read_text())}
JOBS = {j["job_id"]: j for jobs in STREAM.values() for j in jobs}
_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)
app = FastAPI(title="GigSim (student stand-in)")


def load() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"released": 12, "proposals": {}, "keys": {}, "messages": {}, "spent": {}}


def save(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(STATE)


def guard(request: Request, authorization: str = Header(default="")) -> None:
    if authorization != f"Bearer {os.getenv('GIGSIM_API_TOKEN', 'dev-gigsim-token')}":
        raise HTTPException(401, "bad token")
    window = _hits[authorization]
    now = time.time()
    while window and window[0] < now - 60:
        window.popleft()
    if len(window) >= RATE:
        raise HTTPException(429, "rate limited", headers={"Retry-After": "5"})
    window.append(now)
    if request.method == "GET" and random.random() < float(os.getenv("GIGSIM_ERROR_RATE", "0.02")):
        raise HTTPException(503, "temporary marketplace error")


def persona_of(account: str) -> str:
    persona = account.split(":")[0]
    if persona not in PERSONAS:
        raise HTTPException(404, "unknown account")
    return persona


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/jobs", dependencies=[Depends(guard)])
def jobs(account: str, query: str = "", limit: int = 20):
    released = STREAM[persona_of(account)][: load()["released"]]
    q = query.lower()
    return {"jobs": [j for j in released
                     if not q or q in f"{j['title']} {j['description']}".lower()][-limit:]}


@app.get("/jobs/{job_id}", dependencies=[Depends(guard)])
def job(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "no such job")
    return JOBS[job_id]


@app.get("/clients/{client_id}", dependencies=[Depends(guard)])
def client(client_id: str):
    row = CLIENTS.get(client_id)
    if not row:
        raise HTTPException(404, "no such client")
    return {k: v for k, v in row.items() if k != "hidden"}


@app.get("/accounts/{account}", dependencies=[Depends(guard)])
def account(account: str):
    allowance = PERSONAS[persona_of(account)]["weekly_connects"]
    spent = load()["spent"].get(account, 0)
    return {"account": account, "connects": allowance - spent, "spent": spent}


class ProposalIn(BaseModel):
    account: str
    job_id: str
    cover_letter: str
    price: float
    connects: int
    screening_answers: list[str] = []


@app.post("/proposals", dependencies=[Depends(guard)])
def submit(body: ProposalIn, idempotency_key: str = Header(...)):
    with _lock:
        state = load()
        if idempotency_key in state["keys"]:
            return state["proposals"][state["keys"][idempotency_key]] | {"replayed": True}
        if body.job_id not in JOBS:
            raise HTTPException(404, "no such job")
        balance = account(body.account)["connects"]
        if body.connects > balance:
            raise HTTPException(402, "not enough Connects")
        pid = f"prop-{len(state['proposals']) + 1:05d}"
        j = JOBS[body.job_id]
        text = " ".join([body.cover_letter, *body.screening_answers])
        verdict = react(j, CLIENTS[j["client_id"]], text, body.price)
        row = {"proposal_id": pid, **body.model_dump(), "status": "submitted",
               "will_become": verdict["status"], "created": time.time(), "replayed": False}
        state["proposals"][pid] = row
        state["keys"][idempotency_key] = pid
        state["spent"][body.account] = state["spent"].get(body.account, 0) + body.connects
        save(state)
        return row


@app.get("/proposals", dependencies=[Depends(guard)])
def proposals(account: str):
    rows = [p for p in load()["proposals"].values() if p["account"] == account]
    return {"proposals": [{k: v for k, v in p.items() if k != "will_become"} for p in rows]}


@app.get("/messages", dependencies=[Depends(guard)])
def messages(account: str):
    state = load()
    return {"threads": [
        {"proposal_id": pid, "job_id": state["proposals"][pid]["job_id"], "messages": msgs}
        for pid, msgs in state["messages"].items()
        if state["proposals"][pid]["account"] == account]}


class MessageIn(BaseModel):
    account: str
    proposal_id: str
    text: str


@app.post("/messages", dependencies=[Depends(guard)])
def send(body: MessageIn, idempotency_key: str = Header(...)):
    with _lock:
        state = load()
        if idempotency_key in state["keys"]:
            return {"message_id": state["keys"][idempotency_key], "replayed": True}
        row = state["proposals"].get(body.proposal_id)
        if not row or row["account"] != body.account:
            raise HTTPException(404, "no such thread")
        thread = state["messages"].setdefault(body.proposal_id, [])
        mid = f"msg-{body.proposal_id}-{len(thread) + 1}"
        thread.append({"id": mid, "from": "freelancer", "text": body.text, "at": time.time()})
        state["keys"][idempotency_key] = mid
        save(state)
        return {"message_id": mid, "replayed": False}


@app.post("/admin/tick", dependencies=[Depends(guard)])
def tick(new_jobs: int = 3):
    """Advance time: release new jobs and let clients react to submitted proposals."""
    with _lock:
        state = load()
        state["released"] = min(state["released"] + new_jobs, 40)
        changed = []
        for pid, row in state["proposals"].items():
            if row["status"] == "submitted" and row["will_become"] != "submitted":
                row["status"] = row["will_become"]
                text = message_for(row["status"], JOBS[row["job_id"]])
                if text:
                    state["messages"].setdefault(pid, []).append(
                        {"id": f"msg-{pid}-c", "from": "client", "text": text, "at": time.time()})
                changed.append(pid)
        save(state)
        return {"released": state["released"], "updated": changed}
