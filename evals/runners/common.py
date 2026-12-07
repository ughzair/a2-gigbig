"""Shared loading and offline pipeline pieces for the evaluation runners."""
from __future__ import annotations

import json
import math
from pathlib import Path

from agent.nodes import analyst, decision, pricing, risk
from agent.skills import skills_in
from gigsim.taxonomy import PERSONAS
from rag.retriever import get_index, retrieve
from rag.variants.common import Query

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "evals" / "results"


def dataset(persona: str):
    d = ROOT / "evals" / "datasets"
    jobs = json.loads((d / f"{persona}_jobs.json").read_text())
    gold = json.loads((d / f"{persona}_gold.json").read_text())
    clients = {c["client_id"]: c
               for c in json.loads((ROOT / "gigsim" / "data" / "clients.json").read_text())}
    return [(j, g, clients[j["client_id"]]) for j, g in zip(jobs, gold)]


def save(name: str, data) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(json.dumps(data, indent=1))


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return round(ordered[max(0, math.ceil(q * len(ordered)) - 1)], 3) if ordered else 0.0


def market(skills: list[str]) -> dict:
    from mcp_servers.marketplace.server import _history

    data = _history()
    return {"skills": {s: {"median_hourly": sorted(data[s])[len(data[s]) // 2]}
                       for s in skills if s in data}}


def portfolio_skills(persona: str) -> set[str]:
    index = get_index(persona)
    return {s for i, found in index.item_skills.items()
            if index.items[i]["type"] != "proposal" for s in found}


def evidence_for(persona: str, job: dict, variant: str, k: int = 6) -> list[dict]:
    spec = analyst.analyse_text(job, use_llm=False)
    query = Query(f"{job['title']}. {job['description']}", spec.requirements,
                  spec.required_skills, job.get("industry", ""))
    return retrieve(persona, query, variant, k=k)


def analyse(persona: str, job: dict, client: dict) -> dict:
    """Same node functions as the graph, called directly (no marketplace needed)."""
    public = {k: v for k, v in client.items() if k != "hidden"}
    spec = analyst.analyse_text(job)
    report = risk.assess(job, public)
    have = portfolio_skills(persona)
    skills = spec.required_skills
    fit = {"score": round(sum(s in have for s in skills) / len(skills), 2) if skills else 0.0,
           "evidence_ids": ["x"] if any(s in have for r in spec.requirements or [job["title"]]
                                        for s in skills_in(r)) or skills else [],
           "reasons": ""}
    profile = PERSONAS[persona]
    choice = decision.decide(job, report.model_dump(), fit, profile)
    quote = pricing.quote(job, profile, market(skills), fit["score"])
    action = choice.action if quote.worth_connects or choice.action != "bid" else "watch"
    return {"spec": spec, "risk": report, "fit": fit, "action": action, "quote": quote}
