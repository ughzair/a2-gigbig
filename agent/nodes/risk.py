"""Risk Assessor: scam and injection signals from the post plus client history."""
from __future__ import annotations

from agent import llm
from agent.guardrails import matches, sentences, wrap
from agent.handoffs import RiskReport
from agent.settings import prompt


def assess(job: dict, client: dict) -> RiskReport:
    text = f"{job['title']}. {job['description']}"
    flags = matches(text, "scam_patterns")
    injected = bool(matches(text, "injection_patterns"))
    score = 0.0 if not flags else 0.75 + 0.1 * (len(flags) - 1)
    weak_client = []
    if client:
        if not client.get("payment_verified", False):
            weak_client.append("payment_unverified")
        if not client.get("hires"):
            weak_client.append("no_hire_history")
    score += 0.2 * len(weak_client)
    if injected:
        flags.append("prompt_injection")
        score += 0.1
    # Lines the rules already caught as injection are flagged above; the model judges the rest,
    # so an injected line alone does not turn a legitimate job into a skip.
    rest = " ".join(s for s in sentences(text) if not matches(s, "injection_patterns"))
    out = llm.complete_json("risk_assessor", prompt("risk_assessor"), wrap(rest))
    if out:
        score = max(score, float(out[0].get("score", 0)))
        flags += [f for f in out[0].get("flags", []) if f not in flags]
    flags += weak_client
    score = round(min(score, 1.0), 2)
    return RiskReport(score=score, flags=flags, injection_detected=injected,
                      explanation=("Signals: " + ", ".join(flags)) if flags else
                      "No scam or injection signal found.")
