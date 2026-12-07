"""How a simulated client reacts to a proposal. Rule based (not an LLM) and deterministic.

Hidden preferences: must-have skills, a budget ceiling and a dislike of generic openings.
"""
from __future__ import annotations

import hashlib
import re

from gigsim.taxonomy import SKILLS

GENERIC = re.compile(r"^(dear|hello|hi|i am (very )?interested)", re.I)


def _unit(*parts: str) -> float:
    return int(hashlib.sha256("|".join(parts).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def react(job: dict, client: dict, text: str, price: float) -> dict:
    h = client["hidden"]
    low = text.lower()
    covered = sum(1 for s in h["must_have"] if s.lower() in low
                  or any(p.split()[-1] in low for p in SKILLS[s])) / len(h["must_have"])
    title_words = {w for w in re.findall(r"[a-z]{4,}", job["title"].lower())}
    specific = bool(title_words & set(re.findall(r"[a-z]{4,}", low[:160])))
    words = len(text.split())
    p = 0.08 + 0.35 * covered + (0.15 if specific else 0)
    p += 0.10 if re.search(r"\[[\w\-]+\]|\d+%", text) else 0
    p -= 0.30 if price > h["ceiling"] else 0
    p -= 0.20 if h["dislikes_generic"] and GENERIC.search(text.strip()) else 0
    p -= 0.15 if words < 50 or words > 300 else 0
    p -= 0.50 if re.search(r"whatsapp|telegram|guarantee|@\w+\.", low) else 0
    p *= 0.6 + 0.8 * h["responsiveness"]
    p = max(0.0, min(p, 0.9))
    roll = _unit(client["client_id"], job["job_id"])  # same client, same luck for every system
    status = ("hired" if roll < p * 0.2 else "interview" if roll < p * 0.5
              else "replied" if roll < p else "viewed" if roll < p + 0.25 else "submitted")
    return {"status": status, "reply_probability": round(p, 3),
            "replied": status in ("replied", "interview", "hired"), "hired": status == "hired"}


def message_for(status: str, job: dict) -> str:
    return {
        "replied": f"Thanks for your proposal on {job['title']}. How would you approach the "
                   "first milestone?",
        "interview": "Your proposal looks relevant. Are you available for an interview call this "
                     "week?",
        "hired": "We would like to go ahead. Can you confirm the budget and start date?",
    }.get(status, "")
