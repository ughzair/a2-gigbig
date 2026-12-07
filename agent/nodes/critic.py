"""Critic: grounding, personalisation and length. Sends back at most twice (see graph)."""
from __future__ import annotations

import re

from agent import llm
from agent.handoffs import Critique, ProposalDraft
from agent.settings import policy, prompt

GENERIC = re.compile(r"^(dear (sir|client|hiring)|i am (very )?interested|hello,? i am)", re.I)


def critique(job: dict, draft: ProposalDraft) -> tuple[Critique, int]:
    rules = policy()["proposal"]
    words = len(re.sub(r"\[[^\]]*\]", "", draft.cover_letter).split())
    reasons = []
    if words < rules["min_words"]:
        reasons.append(f"Too short ({words} words).")
    if words > rules["max_words"]:
        reasons.append(f"Too long ({words} words).")
    if GENERIC.search(draft.cover_letter):
        reasons.append("Generic opening.")
    if not draft.evidence_ids:
        reasons.append("No claim is backed by evidence.")
    tokens = 0
    if not reasons:
        out = llm.complete_json("critic", prompt("critic"),
                                f"JOB: {job['title']}\nPROPOSAL:\n{draft.cover_letter}")
        if out:
            tokens = out[1]
            if not out[0].get("approve", True):
                reasons = [str(r) for r in out[0].get("reasons", [])][:4]
    return Critique(approve=not reasons, reasons=reasons), tokens
