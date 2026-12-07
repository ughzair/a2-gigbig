"""Model access, routed per node from config. Returns None when no model should be used.

OpenAI-compatible HTTP, disk cache, backoff on rate limits and one fallback model.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time

import httpx

from agent.guardrails import mask
from agent.settings import ROOT, config

log = logging.getLogger("gigbid.llm")
CACHE = ROOT / ".cache" / "llm"
USAGE: list[dict] = []


def available(node: str) -> bool:
    models = config()["models"]
    if models["profile"] == "offline" or node in models.get("rules_only", []):
        return False
    return bool(os.getenv(models["profiles"][models["profile"]]["api_key_env"]))


def complete_json(node: str, system: str, user: str, *, max_tokens: int = 1500,
                  force: bool = False, model: str | None = None) -> tuple[dict, int] | None:
    models = config()["models"]
    if models["profile"] == "offline" or not (force or available(node)):
        return None
    prof = models["profiles"][models["profile"]]
    key = os.getenv(prof["api_key_env"])
    if not key:
        return None
    primary = model or prof["nodes"].get(node, prof["fallback"])
    for name in dict.fromkeys([primary, prof["fallback"]]):
        digest = hashlib.sha256(f"{name}|{system}|{user}".encode()).hexdigest()[:32]
        path = CACHE / f"{digest}.json"
        if path.exists():
            hit = json.loads(path.read_text(encoding="utf-8"))
            USAGE.append({**hit["usage"], "node": node, "cached": True})
            return hit["data"], hit["usage"]["total"]
        result = _call(prof["base_url"], key, name, system, user, max_tokens)
        if result:
            data, usage = result
            USAGE.append({**usage, "node": node, "cached": False})
            CACHE.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"data": data, "usage": usage}), encoding="utf-8")
            return data, usage["total"]
    return None


def _call(base: str, key: str, model: str, system: str, user: str, max_tokens: int):
    body = {"model": model, "temperature": 0.2, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "response_format": {"type": "json_object"}}
    if "gpt-oss" in model:
        body["reasoning_effort"] = "low"
    for attempt in range(int(os.getenv("LLM_RETRIES", "3"))):
        started = time.perf_counter()
        try:
            r = httpx.post(f"{base}/chat/completions", json=body, timeout=60,
                           headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError as exc:
            log.warning("llm transport error: %s", type(exc).__name__)
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 429:
            wait = float(r.headers.get("retry-after", 5 * (attempt + 1)))
            if wait > float(os.getenv("LLM_MAX_WAIT", "40")):
                return None
            time.sleep(wait + 0.5)
            continue
        if r.status_code >= 400:
            log.warning("llm %s %s: %s", model, r.status_code, mask(r.text[:200]))
            time.sleep(1)
            continue
        payload = r.json()
        content = payload["choices"][0]["message"].get("content") or ""
        found = re.search(r"\{.*\}", content, re.S)
        if not found:
            continue
        try:
            data = json.loads(found.group(0))
        except json.JSONDecodeError:
            continue
        u = payload.get("usage", {})
        return data, {"model": model, "prompt": u.get("prompt_tokens", 0),
                      "completion": u.get("completion_tokens", 0),
                      "total": u.get("total_tokens", 0),
                      "seconds": round(time.perf_counter() - started, 2)}
    return None
