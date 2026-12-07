"""Skill extraction: exact alias match first, then embedding similarity for implied skills."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

from rag.embed import embed


@lru_cache
def lexicon() -> dict:
    return yaml.safe_load((Path(__file__).parent / "skills.yaml").read_text(encoding="utf-8"))


@lru_cache
def _patterns() -> dict[str, re.Pattern]:
    return {name: re.compile(
        "|".join(rf"(?<![\w]){re.escape(a)}(?!\w)" if a != "forecast" else a
                 for a in row["aliases"]), re.I)
        for name, row in lexicon().items()}


def named_skills(text: str) -> list[str]:
    return [name for name, pattern in _patterns().items() if pattern.search(text)]


def implied_skill(sentence: str, threshold: float = 0.62) -> str | None:
    names = list(lexicon())
    vectors = embed([f"{n}: {lexicon()[n]['desc']}" for n in names])
    scores = vectors @ embed([sentence])[0]
    best = int(scores.argmax())
    return names[best] if scores[best] >= threshold else None


def skills_in(sentence: str) -> list[str]:
    found = named_skills(sentence)
    if found:
        return found
    implied = implied_skill(sentence)
    return [implied] if implied else []
