"""Scout: run saved searches, de-duplicate and queue new jobs (marketplace read only)."""
from __future__ import annotations

import hashlib
import re


def fingerprint(job: dict) -> str:
    text = re.sub(r"\W+", "", f"{job['title']}{job['description']}".lower())
    return hashlib.sha1(text.encode()).hexdigest()


async def scout(tools, account: str, queries: list[str], seen: set[str]) -> list[dict]:
    fresh = []
    for query in queries or [""]:
        found = await tools.call("marketplace", "search_jobs",
                                 {"account_id": account, "query": query, "limit": 50})
        for job in found["jobs"]:
            key = fingerprint(job)
            if key not in seen and job["job_id"] not in seen:
                seen |= {key, job["job_id"]}
                fresh.append(job)
    return fresh
