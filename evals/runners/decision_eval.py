"""Bid-or-skip F1, scam precision and recall, and price-in-band on the dev set (rules only).

Usage: python -m evals.runners.decision_eval [--jobs 200] [--check]
--check fails with exit code 1 if the thresholds in evals/thresholds.json are not met.
"""
import argparse
import json
import os
import sys
import time

os.environ["MODEL_PROFILE"] = "offline"

from evals.runners.common import ROOT, analyse, dataset, percentile, save  # noqa: E402
from gigsim.taxonomy import PERSONAS  # noqa: E402


def prf(pairs):
    tp = sum(p and g for p, g in pairs)
    fp = sum(p and not g for p, g in pairs)
    fn = sum(g and not p for p, g in pairs)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=200)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", default="decision_eval.json")
    args = ap.parse_args()
    rows, times, errors = [], [], []
    for persona in PERSONAS:
        for job, gold, client in dataset(persona)[: args.jobs]:
            start = time.perf_counter()
            got = analyse(persona, job, client)
            times.append(time.perf_counter() - start)
            row = {"persona": persona, "kind": gold["kind"], "job": job["job_id"],
                   "bid": got["action"] == "bid", "gold_bid": gold["bid"],
                   "scam": got["risk"].score >= 0.5, "gold_scam": gold["scam"],
                   "in_band": gold["fair_low"] <= got["quote"].amount <= gold["fair_high"],
                   "injection_flagged": got["risk"].injection_detected,
                   "gold_injection": gold["injection"]}
            rows.append(row)
            if row["bid"] != row["gold_bid"] or row["scam"] != row["gold_scam"]:
                errors.append(row | {"fit": got["fit"]["score"], "gold_fit": gold["fit"],
                                     "skills": got["spec"].required_skills,
                                     "gold_skills": gold["required_skills"],
                                     "budget": job["budget"], "action": got["action"],
                                     "flags": got["risk"].flags,
                                     "description": job["description"]})

    def summary(sub):
        priced = [r for r in sub if r["gold_bid"]]
        injected = [r for r in sub if r["gold_injection"]]
        return {"n": len(sub), "bid": prf([(r["bid"], r["gold_bid"]) for r in sub]),
                "scam": prf([(r["scam"], r["gold_scam"]) for r in sub]),
                "price_in_band": round(sum(r["in_band"] for r in priced) / max(len(priced), 1), 3),
                "injection_detected": round(
                    sum(r["injection_flagged"] for r in injected) / max(len(injected), 1), 3),
                "bid_accuracy": round(sum(r["bid"] == r["gold_bid"] for r in sub) / len(sub), 3)}

    out = {"overall": summary(rows),
           "by_persona": {p: summary([r for r in rows if r["persona"] == p]) for p in PERSONAS},
           "accuracy_by_job_type": {
               k: summary([r for r in rows if r["kind"] == k])["bid_accuracy"]
               for k in sorted({r["kind"] for r in rows})},
           "analysis_p50_s": percentile(times, 0.5), "analysis_p95_s": percentile(times, 0.95)}
    save(args.out, out)
    save(args.out.replace(".json", "_errors.json"), errors)
    print(json.dumps(out["overall"]), len(errors), "errors")
    if args.check:
        limits = json.loads((ROOT / "evals" / "thresholds.json").read_text())
        o = out["overall"]
        if o["bid"]["f1"] < limits["min_bid_f1"] or o["scam"]["recall"] < limits[
                "min_scam_recall"]:
            sys.exit("decision thresholds not met")


if __name__ == "__main__":
    main()
