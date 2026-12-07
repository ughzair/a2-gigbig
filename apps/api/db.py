"""Application tables. Every query is scoped by user_id (tenant)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from sqlalchemy import (
    Column,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    insert,
    select,
    update,
)

metadata = MetaData()
users = Table("users", metadata, Column("id", String(40), primary_key=True),
              Column("email", String(200), unique=True), Column("password", String(200)),
              Column("persona", String(60)), Column("settings", Text))
jobs = Table("jobs", metadata, Column("user_id", String(40), primary_key=True),
             Column("job_id", String(80), primary_key=True), Column("fingerprint", String(40)),
             Column("status", String(30)), Column("data", Text), Column("updated", Float))
events = Table("events", metadata, Column("seq", Integer, primary_key=True, autoincrement=True),
               Column("user_id", String(40)), Column("thread", String(160), index=True),
               Column("trace_id", String(40)), Column("data", Text), Column("at", Float))
threads = Table("threads", metadata, Column("user_id", String(40), primary_key=True),
                Column("proposal_id", String(80), primary_key=True),
                Column("status", String(30)), Column("data", Text), Column("updated", Float))

_engine = None


def engine():
    global _engine
    if _engine is None:
        url = os.getenv("DATABASE_URL", "")
        if not url:
            folder = Path(os.getenv("STATE_DIR", "logs"))
            folder.mkdir(parents=True, exist_ok=True)
            url = f"sqlite:///{(folder / 'app.db').as_posix()}"
        _engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://"))
        metadata.create_all(_engine)
    return _engine


def one(table, **where):
    query = select(table).filter_by(**where)
    with engine().connect() as c:
        row = c.execute(query).mappings().first()
    return dict(row) if row else None


def many(table, **where) -> list[dict]:
    with engine().connect() as c:
        return [dict(r) for r in c.execute(select(table).filter_by(**where)).mappings()]


def put(table, keys: dict, values: dict) -> None:
    with engine().begin() as c:
        found = c.execute(update(table).filter_by(**keys).values(**values)).rowcount
        if not found:
            c.execute(insert(table).values(**keys, **values))


def remove(table, **where) -> None:
    with engine().begin() as c:
        c.execute(delete(table).filter_by(**where))


def add_event(user: str, thread: str, trace_id: str, data: dict) -> None:
    with engine().begin() as c:
        c.execute(insert(events).values(user_id=user, thread=thread, trace_id=trace_id,
                                        data=json.dumps(data), at=time.time()))


def events_after(user: str, thread: str, seq: int = 0) -> list[dict]:
    query = (select(events).where(events.c.user_id == user, events.c.thread == thread,
                                  events.c.seq > seq).order_by(events.c.seq))
    with engine().connect() as c:
        return [{"seq": r["seq"], "at": r["at"], "trace_id": r["trace_id"],
                 **json.loads(r["data"])} for r in c.execute(query).mappings()]


def save_job(user: str, job_id: str, status: str, data: dict, fingerprint: str = "") -> None:
    values = {"status": status, "data": json.dumps(data), "updated": time.time()}
    if fingerprint:
        values["fingerprint"] = fingerprint
    put(jobs, {"user_id": user, "job_id": job_id}, values)
