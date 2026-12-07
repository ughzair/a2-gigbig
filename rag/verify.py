"""Claim verification: split a draft into claims and check each against its evidence."""
from __future__ import annotations

import json
import re

from agent import llm
from agent.guardrails import sentences
from agent.handoffs import Claim
from agent.settings import prompt
from agent.skills import named_skills
from rag.embed import rerank

CITE = re.compile(r"\[([\w\-]+(?:\s*[,;]\s*[\w\-]+)*)\]")
EXPERIENCE = re.compile(
    r"\b(I|we)\s+(?:have\s+)?(built|used|delivered|designed|deployed|developed|created|led|"
    r"implemented|worked|shipped|automated|wrote|reduced|cut|raised|bring|speciali[sz]e)\b|"
    r"\bI\s+am\s+(?:a|an|certified|experienced|skilled)\b|"
    r"\b(my|our)\s+(experience|work|projects?|clients?|background)\b|\byears?\b|"
    r"\bon that project\b|\bI have\b|\bexpert\b|\bcertified\b", re.I)
NUMBER = re.compile(r"\d+(?:\.\d+)?%?")
SUPPORT_THRESHOLD = -4.0  # cross-encoder logit


def cited_ids(sentence: str) -> list[str]:
    return [i.strip() for group in CITE.findall(sentence) for i in re.split(r"[,;]", group)]


def _sentences_with_citations(text: str) -> list[str]:
    """Keep a citation that follows the full stop attached to its sentence."""
    out: list[str] = []
    for s in sentences(text):
        if out and CITE.fullmatch(s.rstrip(".")):
            out[-1] += " " + s
        else:
            out.append(s)
    return out


def split_claims(text: str) -> list[str]:
    return [s for s in _sentences_with_citations(text)
            if CITE.search(s) or EXPERIENCE.search(s)]


def check(claim: str, evidence: dict[str, dict]) -> str:
    cited = [evidence[i] for i in cited_ids(claim) if i in evidence]
    if not cited:
        return "unsupported"
    body = " ".join(f"{e['title']}. {e['text']}" for e in cited)
    bare = CITE.sub("", claim)
    # Every number and every named tool in the claim must appear in the cited evidence.
    if set(NUMBER.findall(bare)) - set(NUMBER.findall(body)):
        return "unsupported"
    if set(named_skills(bare)) - set(named_skills(body)):
        return "unsupported"
    score = max(rerank(bare, [f"{e['title']}. {e['text']}"[:1200] for e in cited]))
    return "supported" if score > SUPPORT_THRESHOLD else "partial"


def verify(text: str, evidence: list[dict]) -> list[Claim]:
    by_id = {e["id"]: e for e in evidence}
    claims = [Claim(text=s, evidence_ids=[i for i in cited_ids(s) if i in by_id],
                    status=check(s, by_id)) for s in split_claims(text)]
    doubtful = [c for c in claims if c.status == "partial"]
    if doubtful:
        listing = json.dumps([{"n": n, "claim": c.text,
                               "evidence": [by_id[i]["text"][:400] for i in c.evidence_ids]}
                              for n, c in enumerate(doubtful)])
        out = llm.complete_json("verifier", prompt("verifier"), listing)
        if out:
            for v in out[0].get("verdicts", []):
                if isinstance(v.get("n"), int) and 0 <= v["n"] < len(doubtful) and v.get(
                        "status") in ("supported", "partial", "unsupported"):
                    doubtful[v["n"]].status = v["status"]
    return claims


def remove_unsupported(text: str, claims: list[Claim]) -> str:
    bad = {c.text for c in claims if c.status == "unsupported"}
    paragraphs = []
    for paragraph in text.split("\n\n"):
        kept = [s for s in _sentences_with_citations(paragraph) if s not in bad]
        if kept:
            paragraphs.append(" ".join(kept))
    return "\n\n".join(paragraphs)
