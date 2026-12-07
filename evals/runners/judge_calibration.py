"""Cohen's kappa between YOUR labels and the LLM judge.

Step 1: python -m evals.runners.judge_calibration make    -> writes judge_labels.csv (30 rows)
Step 2: fill the human_score column (1-5) yourself, without looking at judge scores.
Step 3: python -m evals.runners.judge_calibration score
"""
import csv
import json
import sys

from evals.runners.common import RESULTS, save

SHEET = RESULTS / "judge_labels.csv"


def kappa(a, b):
    """Quadratic-weighted Cohen's kappa on a 1-5 scale."""
    n = len(a)
    cats = range(1, 6)
    num = den = 0.0
    for i in cats:
        for j in cats:
            w = (i - j) ** 2 / 16
            num += w * sum(x == i and y == j for x, y in zip(a, b)) / n
            den += w * (a.count(i) / n) * (b.count(j) / n)
    return 1 - num / den if den else 1.0


def proposals():
    rows = []
    for name in ("writer_120b", "writer_20b"):
        path = RESULTS / f"llm_{name}_proposals.json"
        if path.exists():
            rows += [r | {"id": f"{name}:{r['job']}"} for r in json.loads(path.read_text())]
    return sorted(rows, key=lambda r: r["job"])[:30]


def main():
    if sys.argv[1:] == ["make"]:
        with open(SHEET, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "proposal", "human_score"])
            for r in proposals():
                w.writerow([r["id"], r["final"], ""])
        print("wrote", SHEET)
        return
    judged = {r["id"]: r["judge"] for r in proposals()}
    with open(SHEET, encoding="utf-8") as f:
        pairs = [(int(r["human_score"]), int(judged[r["id"]])) for r in csv.DictReader(f)
                 if r["human_score"].strip() and judged.get(r["id"])]
    if len(pairs) < 30:
        sys.exit(f"only {len(pairs)} labelled rows; 30 are needed")
    human, model = [list(x) for x in zip(*pairs)]
    result = {"n": len(pairs), "weighted_kappa": round(kappa(human, model), 3),
              "exact_agreement": round(sum(h == m for h, m in pairs) / len(pairs), 3)}
    save("judge_calibration.json", result)
    print(result)


if __name__ == "__main__":
    main()
