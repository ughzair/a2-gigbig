"""Explicit rules that decide what may enter long-term memory. Raw tool output never does."""
from __future__ import annotations

import re

from agent.guardrails import mask, sentences

PROMOTE_AFTER = 2  # a style habit must show up in two separate edits
WATCHED_WORDS = {"passionate", "excited", "thrilled", "expert", "perfect", "guru", "ninja",
                 "dear", "hardworking", "leverage", "delve", "seamless", "robust"}


def style_signals(before: str, after: str) -> list[str]:
    """Diff one user edit into candidate style rules."""
    signals = []
    old, new = sentences(before), sentences(after)
    if len(old) > 1 and old[0] not in new and old[1] in new:
        signals.append("cut_first_sentence")
    removed = (set(re.findall(r"[a-z]+", before.lower()))
               - set(re.findall(r"[a-z]+", after.lower())))
    signals += [f"avoid_word:{w}" for w in sorted(removed & WATCHED_WORDS)]
    if len(after.split()) < 0.75 * len(before.split()):
        signals.append("shorter")
    return signals


def describe(rule: str) -> str:
    if rule == "cut_first_sentence":
        return "Do not open with a throat-clearing first sentence."
    if rule == "shorter":
        return "Keep proposals short."
    return f"Never use the word '{rule.split(':', 1)[1]}'."


def apply_style(text: str, rules: list[str]) -> str:
    """Enforce the mechanical rules even if the writer ignores them."""
    if "cut_first_sentence" in rules:
        first = sentences(text)[:1]
        if first and len(sentences(text)) > 2:
            text = text.replace(first[0], "", 1).lstrip()
    for rule in rules:
        if rule.startswith("avoid_word:"):
            text = re.sub(rf"\b{rule.split(':', 1)[1]}\b ?", "", text, flags=re.I)
    return text


def outcome_record(category: str, status: str, cover_letter: str) -> dict | None:
    """Only replies, interviews and hires are promoted, and only the opening line."""
    if status not in ("replied", "interview", "hired"):
        return None
    opening = sentences(cover_letter)[:1]
    return {"category": category, "status": status,
            "opening": mask(opening[0]) if opening else ""}
