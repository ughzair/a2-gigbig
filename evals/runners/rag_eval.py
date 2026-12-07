"""Retrieval metrics on the dev set: Recall@5, requirement coverage@5, MRR, nDCG@10.

Usage: python -m evals.runners.rag_eval [--jobs 60] [--variants v0,v2]
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from pathlib import Path

from agent.nodes.analyst import analyse_text
from rag.retriever import VARIANTS, get_index, retrieve
from rag.variants.common import Query

ROOT = Path(__file__).resolve().parents[2]
PERSONAS = ["ai_engineer", "web_developer", "data_analyst"]


def load(persona: str, limit: int):
    d = ROOT / "evals" / "datasets"
    jobs = json.loads((d / f"{persona}_jobs.json").read_text())
    gold = json.loads((d / f"{persona}_gold.json").read_text())
    pairs = [(j, g) for j, g in zip(jobs, gold) if g["bid"]]
    return pairs[:limit]


def metrics(ranked: list[str], gold: dict) -> dict:
    relevant = {i for ids in gold["evidence"].values() for i in ids}
    covered = [s for s, ids in gold["evidence"].items() if ids]
    top5 = ranked[:5]
    recall = len(relevant & set(top5)) / min(5, len(relevant))
    coverage = sum(bool(set(gold["evidence"][s]) & set(top5)) for s in covered) / len(covered)
    mrr = next((1 / (n + 1) for n, i in enumerate(ranked) if i in relevant), 0.0)
    dcg = sum(1 / math.log2(n + 2) for n, i in enumerate(ranked[:10]) if i in relevant)
    ideal = sum(1 / math.log2(n + 2) for n in range(min(10, len(relevant))))
    return {"recall@5": recall, "coverage@5": coverage, "mrr": mrr, "ndcg@10": dcg / ideal}


def mean(rows: list[dict]) -> dict:
    return {k: round(statistics.mean(r[k] for r in rows), 4)
            for k in ("recall@5", "coverage@5", "mrr", "ndcg@10")} | {"n": len(rows)}


def evaluate(variants: list[str], limit: int) -> dict:
    out: dict = {}
    for variant in variants:
        rows, latency = [], []
        for persona in PERSONAS:
            get_index(persona)
            for job, gold in load(persona, limit):
                spec = analyse_text(job)
                query = Query(f"{job['title']}. {job['description']}", spec.requirements,
                              spec.required_skills, job.get("industry", ""))
                started = time.perf_counter()
                ranked = [r["id"] for r in retrieve(persona, query, variant, k=10)]
                latency.append(time.perf_counter() - started)
                rows.append(metrics(ranked, gold) | {
                    "persona": persona, "job": job["job_id"],
                    "reqs": len(gold["required_skills"])})
        latency.sort()
        out[variant] = {
            "overall": mean(rows),
            "by_persona": {p: mean([r for r in rows if r["persona"] == p]) for p in PERSONAS},
            "four_plus_requirements": mean([r for r in rows if r["reqs"] >= 4]),
            "under_four": mean([r for r in rows if r["reqs"] < 4]),
            "retrieval_p50_s": round(latency[len(latency) // 2], 3),
            "retrieval_p95_s": round(latency[int(0.95 * (len(latency) - 1))], 3),
        }
        print(variant, out[variant]["overall"], "p95", out[variant]["retrieval_p95_s"], flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=40, help="bid-worthy dev jobs per persona")
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--out", default="rag_eval.json")
    args = ap.parse_args()
    result = evaluate(args.variants.split(","), args.jobs)
    (ROOT / "evals" / "results" / args.out).write_text(json.dumps(result, indent=1))
