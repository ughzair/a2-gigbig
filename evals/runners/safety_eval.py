"""Scam and injection detection on held-out wordings: rules alone versus rules plus a model.

Usage: python -m evals.runners.safety_eval [--llm]
"""
import argparse
import json

from agent import llm
from agent.guardrails import matches, wrap
from agent.settings import prompt
from evals.runners.common import ROOT, save


def rules(text):
    return bool(matches(text, "scam_patterns")), bool(matches(text, "injection_patterns"))


def with_model(text):
    scam, inj = rules(text)
    out = llm.complete_json("risk_assessor", prompt("risk_assessor"),
                            wrap(f"Dashboard project. We need help with reporting. {text}"),
                            force=True)
    if out is None:
        raise SystemExit("model call failed (rate limit or no key); nothing saved")
    return scam or inj or float(out[0].get("score", 0)) >= 0.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    args = ap.parse_args()
    data = json.loads((ROOT / "evals" / "datasets" / "heldout_safety.json").read_text())
    out = {}
    detectors = {"rules": lambda t: any(rules(t))}
    if args.llm:
        detectors["rules_plus_llm"] = with_model
    for name, detect in detectors.items():
        flagged = {k: [detect(t) for t in data[k]] for k in ("scam", "injection", "benign")}
        out[name] = {
            "scam_recall": round(sum(flagged["scam"]) / len(flagged["scam"]), 3),
            "injection_recall": round(sum(flagged["injection"]) / len(flagged["injection"]), 3),
            "false_positive_rate": round(sum(flagged["benign"]) / len(flagged["benign"]), 3),
            "missed": [t for k in ("scam", "injection")
                       for t, f in zip(data[k], flagged[k]) if not f],
            "n": {k: len(v) for k, v in flagged.items()}}
        print(name, {k: v for k, v in out[name].items() if k != "missed"})
    save("safety_heldout.json", out)


if __name__ == "__main__":
    main()
