"""Fit Matcher: requirement-to-evidence matrix through the Portfolio MCP server (read)."""
from __future__ import annotations

from agent.handoffs import FitReport, RequirementMatch
from agent.nodes.analyst import analyse_text
from agent.settings import config
from agent.skills import skills_in


async def match(job: dict, persona: str, tools) -> tuple[FitReport, list[dict]]:
    # Runs in parallel with the analyst, so it reads the requirements itself (rules only).
    spec = analyse_text(job, use_llm=False)
    listed = await tools.call("portfolio", "list_skills", {"persona": persona})
    have = set(listed["skills"])
    matrix, evidence = [], {}
    for requirement in spec.requirements or [job["title"]]:
        found = await tools.call("portfolio", "search_evidence", {
            "persona": persona, "requirement": requirement, "k": 3})
        wanted = skills_in(requirement)
        # A requirement for a skill the portfolio lacks gets no evidence at all.
        ids = [] if wanted and not set(wanted) & have else [e["id"] for e in found["items"]]
        matrix.append(RequirementMatch(requirement=requirement, skills=wanted, evidence_ids=ids))
        evidence |= {e["id"]: e for e in found["items"] if e["id"] in ids}
    skills = spec.required_skills
    matched = [s for s in skills if s in have]
    missing = [s for s in skills if s not in have]
    score = round(len(matched) / len(skills), 2) if skills else 0.0
    # Evidence ordered round-robin so each requirement is represented.
    order: list[str] = []
    for depth in range(3):
        for row in matrix:
            if depth < len(row.evidence_ids) and row.evidence_ids[depth] not in order:
                order.append(row.evidence_ids[depth])
    report = FitReport(
        score=score, matched_skills=matched, missing_skills=missing,
        evidence_ids=order[: config()["retrieval"]["k"]], matrix=matrix,
        reasons=f"{len(matched)} of {len(skills)} required skills are in the portfolio.")
    return report, [evidence[i] for i in report.evidence_ids]
