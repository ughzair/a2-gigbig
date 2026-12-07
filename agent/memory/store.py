"""Style memory and outcome memory on a LangGraph BaseStore, scoped per user."""
from __future__ import annotations

import uuid

from agent.memory import promotion_rules as rules


async def record_edit(store, user: str, before: str, after: str) -> list[str]:
    promoted = []
    for signal in rules.style_signals(before, after):
        key = signal.replace(".", "_")
        seen = await store.aget((user, "style_candidates"), key)
        count = (seen.value["count"] if seen else 0) + 1
        await store.aput((user, "style_candidates"), key, {"rule": signal, "count": count})
        if count >= rules.PROMOTE_AFTER:
            await store.aput((user, "style"), key,
                             {"rule": signal, "text": rules.describe(signal), "count": count})
            promoted.append(signal)
    return promoted


async def style_rules(store, user: str) -> list[dict]:
    return [i.value | {"key": i.key} for i in await store.asearch((user, "style"), limit=50)]


async def record_outcome(store, user: str, category: str, status: str, letter: str,
                         key: str | None = None) -> bool:
    record = rules.outcome_record(category, status, letter)
    if not record:
        return False
    await store.aput((user, "outcomes"), key or uuid.uuid4().hex, record)
    return True


async def outcomes(store, user: str, category: str | None = None) -> list[dict]:
    items = await store.asearch((user, "outcomes"), limit=200)
    return [i.value | {"key": i.key} for i in items
            if category is None or i.value["category"] == category]


async def delete(store, user: str, kind: str, key: str) -> None:
    await store.adelete((user, kind), key)
    if kind == "style":
        await store.adelete((user, "style_candidates"), key)
