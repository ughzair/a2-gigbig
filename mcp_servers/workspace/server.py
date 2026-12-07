"""Workspace MCP server: local mock calendar and email drafts (nothing is ever sent)."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from mcp_servers.common import serve

mcp = FastMCP("gigbid-workspace", stateless_http=True)
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True)


def _path() -> Path:
    return Path(os.getenv("WORKSPACE_STATE", "logs/workspace.json"))


def _load() -> dict:
    return json.loads(_path().read_text()) if _path().exists() else {"holds": {}, "emails": {}}


def _save(state: dict) -> None:
    _path().parent.mkdir(parents=True, exist_ok=True)
    _path().write_text(json.dumps(state))


class Slots(BaseModel):
    slots: list[str]


class Created(BaseModel):
    id: str
    replayed: bool


@mcp.tool(annotations=READ)
def free_slots(account_id: str, count: Annotated[int, Field(ge=1, le=10)] = 3) -> Slots:
    """Free 30-minute interview slots on working days."""
    held = {h["start"] for h in _load()["holds"].values() if h["account"] == account_id}
    day = datetime.now().replace(minute=0, second=0, microsecond=0)
    slots: list[str] = []
    while len(slots) < count:
        day += timedelta(days=1)
        if day.weekday() < 5:
            for hour in (11, 16):
                slot = day.replace(hour=hour).strftime("%a %d %b %H:%M")
                if slot not in held and len(slots) < count:
                    slots.append(slot)
    return Slots(slots=slots)


def _create(kind: str, key: str, row: dict) -> Created:
    state = _load()
    for existing, value in state[kind].items():
        if value.get("key") == key:
            return Created(id=existing, replayed=True)
    new_id = uuid.uuid4().hex[:10]
    state[kind][new_id] = row | {"key": key}
    _save(state)
    return Created(id=new_id, replayed=False)


@mcp.tool(annotations=WRITE)
def create_interview_hold(account_id: str, start: str, title: str,
                          idempotency_key: Annotated[str, Field(min_length=8)]) -> Created:
    """Place a tentative calendar hold for an interview."""
    return _create("holds", idempotency_key,
                   {"account": account_id, "start": start, "title": title})


@mcp.tool(annotations=WRITE)
def create_email_draft(account_id: str, subject: str, body: str,
                       idempotency_key: Annotated[str, Field(min_length=8)]) -> Created:
    """Save an email draft. It is never sent by this server."""
    return _create("emails", idempotency_key,
                   {"account": account_id, "subject": subject, "body": body})


def main() -> None:
    serve(mcp, 8103)


if __name__ == "__main__":
    main()
