"""Aggregate real Upwork postings (Kaggle, asaniczka datasets) into per-skill price statistics.

Input: data/kaggle/all_upwork_jobs_*.csv (git-ignored). Output: data/market_stats.json.
Skills are matched on job titles only, so rare tools have small samples; n is recorded.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gigsim.taxonomy import SKILLS  # noqa: E402

csv.field_size_limit(10**8)
PATTERNS = {s: re.compile(rf"(?<![\w.]){re.escape(s)}(?![\w])", re.I) for s in SKILLS}


def quartiles(values: list[float]) -> tuple[float, float, float]:
    v = sorted(values)
    return tuple(round(v[int(q * (len(v) - 1))], 1) for q in (0.25, 0.5, 0.75))


def main() -> None:
    hourly = {s: [] for s in SKILLS}
    fixed = {s: [] for s in SKILLS}
    rows = 0
    seen: set[str] = set()
    for path in sorted((ROOT / "data" / "kaggle").glob("all_upwork_jobs_*.csv")):
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["link"] in seen:
                    continue
                seen.add(r["link"])
                rows += 1
                for skill, pattern in PATTERNS.items():
                    if not pattern.search(r["title"]):
                        continue
                    low, high = r["hourly_low"], r["hourly_high"]
                    if low and high:
                        mid = (float(low) + float(high)) / 2
                        if 3 <= mid <= 200:
                            hourly[skill].append(mid)
                    elif r["budget"] and 5 <= float(r["budget"]) <= 20000:
                        fixed[skill].append(float(r["budget"]))
    out = {}
    for s in SKILLS:
        if hourly[s]:
            lo, med, hi = quartiles(hourly[s])
            out[s] = {"n_hourly": len(hourly[s]), "hourly_p25": lo, "hourly_median": med,
                      "hourly_p75": hi, "n_fixed": len(fixed[s]),
                      "fixed_median": quartiles(fixed[s])[1] if fixed[s] else None}
    (ROOT / "data" / "market_stats.json").write_text(
        json.dumps({"source": "kaggle asaniczka/all-jobs-on-upwork-200k-plus",
                    "unique_postings": rows, "skills": out}, indent=1))
    print(rows, "postings;", len(out), "skills")
    for s, r in out.items():
        print(f"{s:16} n={r['n_hourly']:6} median={r['hourly_median']}")


if __name__ == "__main__":
    main()
