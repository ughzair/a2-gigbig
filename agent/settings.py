"""Configuration loading. Rules and models come from files, never from code."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


@lru_cache
def config() -> dict:
    cfg = yaml.safe_load((ROOT / "agent" / "config.yaml").read_text(encoding="utf-8"))
    cfg["models"]["profile"] = os.getenv("MODEL_PROFILE") or cfg["models"]["profile"]
    cfg["marketplace"]["mode"] = os.getenv("MARKETPLACE_MODE") or cfg["marketplace"]["mode"]
    cfg["retrieval"]["variant"] = os.getenv("RAG_VARIANT") or cfg["retrieval"]["variant"]
    return cfg


def policy() -> dict:
    """Re-read on every call so a policy update applies without a restart."""
    path = Path(os.getenv("POLICY_FILE") or ROOT / "data" / "policy_pack" / "rules.yaml")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def prompt(node: str, version: int = 1) -> str:
    return (ROOT / "agent" / "prompts" / f"{node}.v{version}.md").read_text(encoding="utf-8")
