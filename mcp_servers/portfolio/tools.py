"""Read-only portfolio operations used by the MCP tools."""
from __future__ import annotations

import os
from pathlib import Path

from rag.ingest.loaders import load_file
from rag.retriever import get_index, retrieve
from rag.variants.common import Query


def default_persona() -> str:
    return os.getenv("PORTFOLIO_PERSONA", "ai_engineer")


_loaded_dirs: set[str] = set()


def resolve(persona: str) -> str:
    """'persona@user' gets a private index only if that user uploaded something."""
    base, _, user = persona.partition("@")
    private = Path(os.getenv("UPLOAD_DIR", "logs/uploads")) / persona
    return persona if user and private.is_dir() else base


def ensure(persona: str) -> None:
    """Load the user's own folder (PORTFOLIO_DIR) and uploads into the index once."""
    for root in filter(None, [os.getenv("PORTFOLIO_DIR"),
                              f"{os.getenv('UPLOAD_DIR', 'logs/uploads')}/{persona}"]):
        folder = Path(root)
        files = [p for p in folder.rglob("*")
                 if p.suffix.lower() in (".md", ".pdf", ".py", ".ts", ".txt", ".sql")
                 ] if folder.is_dir() else []
        new = [p for p in files if f"{persona}:{p}:{p.stat().st_mtime}" not in _loaded_dirs]
        if new:
            get_index(persona).add([load_file(persona, p.name, p.read_bytes()) for p in new])
            _loaded_dirs.update(f"{persona}:{p}:{p.stat().st_mtime}" for p in new)


def _public(item: dict, skills: list[str]) -> dict:
    return {k: item[k] for k in ("id", "type", "title", "source", "date", "outcome", "industry",
                                 "text")} | {"skills_detected": skills}


def search(persona: str, requirement: str, k: int, types: list[str], industry: str) -> list[dict]:
    from agent.settings import config

    persona = resolve(persona)
    ensure(persona)
    index = get_index(persona)
    query = Query(requirement, [requirement], industry=industry)
    hits = retrieve(persona, query, config()["retrieval"]["variant"], k=40)
    hits = [h for h in hits if (not types or h["type"] in types)
            and (not industry or h["industry"] == industry)]
    return [_public(h, index.item_skills[h["id"]]) for h in hits[:k]]


def item(persona: str, item_id: str) -> dict:
    persona = resolve(persona)
    ensure(persona)
    index = get_index(persona)
    if item_id not in index.items:
        raise ValueError(f"unknown portfolio item: {item_id}")
    return _public(index.items[item_id], index.item_skills[item_id])


def skills(persona: str) -> list[str]:
    persona = resolve(persona)
    ensure(persona)
    index = get_index(persona)
    return sorted({s for i, found in index.item_skills.items()
                   if index.items[i]["type"] != "proposal" for s in found})
