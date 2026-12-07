"""Compliance Guard: enforces data/policy_pack/rules.yaml. No tools, no model."""
from __future__ import annotations

import re

from agent.guardrails import sentences
from agent.handoffs import ComplianceVerdict
from agent.settings import policy


def enforce(text: str, min_words: int = 25) -> tuple[str, ComplianceVerdict]:
    rules = policy()["block_patterns"]
    removed, reasons, paragraphs = [], [], []
    for paragraph in text.split("\n\n"):
        kept = []
        for sentence in sentences(paragraph):
            bare = re.sub(r"\[[^\]]*\]", "", sentence)  # evidence ids are not phone numbers
            hits = [n for n, p in rules.items() if re.search(p, bare, re.I)]
            if hits:
                removed.append(sentence)
                reasons += [f"Removed: {h}" for h in hits]
            else:
                kept.append(sentence)
        if kept:
            paragraphs.append(" ".join(kept))
    clean = "\n\n".join(paragraphs)
    allowed = len(clean.split()) >= min_words
    if not allowed:
        reasons.append("Blocked: too little text is left after removing violations.")
    return clean, ComplianceVerdict(allowed=allowed, removed=removed,
                                    reasons=list(dict.fromkeys(reasons)))
