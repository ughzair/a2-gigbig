"""Simulated reply and hire rate per retrieval variant on one fixed job set (template writer).

Also runs extension X2: two opening strategies on the same jobs with an exact McNemar test.
"""
import math
import os
import time

os.environ["MODEL_PROFILE"] = "offline"

from agent.nodes import compliance, pricing, verifier, writer  # noqa: E402
from evals.runners.common import (  # noqa: E402
    analyse,
    dataset,
    evidence_for,
    market,
    percentile,
    portfolio_skills,
    save,
)
from gigsim.client_model import react  # noqa: E402
from gigsim.taxonomy import PERSONAS  # noqa: E402
from rag.retriever import VARIANTS, get_index  # noqa: E402

PER_PERSONA = 50


def jobs():
    for persona in PERSONAS:
        get_index(persona)
        for job, gold, client in [r for r in dataset(persona) if r[1]["bid"]][:PER_PERSONA]:
            yield persona, job, gold, client


def propose(persona, job, variant, strategy="evidence_first"):
    start = time.perf_counter()
    spec = analyse(persona, job, {})["spec"]
    evidence = evidence_for(persona, job, variant)
    have = portfolio_skills(persona)
    skills = [s for s in spec.required_skills if s in have]
    data = writer.template(job, skills, evidence)
    draft, unsupported = verifier.verify_draft(job["job_id"], data, evidence)
    text = draft.cover_letter
    if strategy == "question_first":
        rest = text.split("\n\n", 1)[-1]
        text = ("What would a good first milestone look like for you, and which data can I see "
                "first?\n\n" + rest)
    text, _ = compliance.enforce(text)
    price = pricing.quote(job, PERSONAS[persona], market(spec.required_skills), 1.0).amount
    return text, price, unsupported, time.perf_counter() - start


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2**n)


def main():
    out, rows = {}, list(jobs())
    for variant in VARIANTS:
        replies = hires = unsupported = 0
        probability, times = 0.0, []
        for persona, job, _, client in rows:
            text, price, bad, seconds = propose(persona, job, variant)
            result = react(job, client, text, price)
            replies += result["replied"]
            hires += result["hired"]
            probability += result["reply_probability"]
            unsupported += bad
            times.append(seconds)
        n = len(rows)
        out[variant] = {"n": n, "reply_rate": round(replies / n, 3),
                        "hire_rate": round(hires / n, 3),
                        "mean_reply_probability": round(probability / n, 4),
                        "unsupported_per_proposal": round(unsupported / n, 3),
                        "p95_s": percentile(times, 0.95)}
        print(variant, out[variant], flush=True)
    save("gigsim_outcomes.json", out)

    a, b = [], []
    for persona, job, _, client in rows:
        for bucket, strategy in ((a, "evidence_first"), (b, "question_first")):
            text, price, _, _ = propose(persona, job, "v9", strategy)
            bucket.append(react(job, client, text, price))
    only_a = sum(x["replied"] and not y["replied"] for x, y in zip(a, b))
    only_b = sum(y["replied"] and not x["replied"] for x, y in zip(a, b))
    experiment = {
        "n": len(rows),
        "evidence_first_reply_rate": round(sum(x["replied"] for x in a) / len(a), 3),
        "question_first_reply_rate": round(sum(x["replied"] for x in b) / len(b), 3),
        "only_evidence_first_replied": only_a, "only_question_first_replied": only_b,
        "mcnemar_exact_p": round(mcnemar(only_a, only_b), 6)}
    print(experiment)
    save("ab_experiment.json", experiment)


if __name__ == "__main__":
    main()
