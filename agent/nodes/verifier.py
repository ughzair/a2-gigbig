"""Verification step: drop unsupported claims before the Critic sees the draft."""
from agent.handoffs import ProposalDraft
from rag.verify import remove_unsupported, verify


def verify_draft(job_id: str, data: dict, evidence: list[dict]) -> tuple[ProposalDraft, int]:
    letter = data["cover_letter"]
    claims = verify(letter, evidence)
    unsupported = sum(c.status == "unsupported" for c in claims)
    answers = []
    all_claims = [c for c in claims if c.status != "unsupported"]
    for answer in data.get("screening_answers", []):
        found = verify(answer, evidence)
        unsupported += sum(c.status == "unsupported" for c in found)
        all_claims += [c for c in found if c.status != "unsupported"]
        answers.append(remove_unsupported(answer, found)
                       or "I do not have portfolio evidence for this question.")
    return ProposalDraft(
        job_id=job_id, cover_letter=remove_unsupported(letter, claims), screening_answers=answers,
        evidence_ids=sorted({i for c in all_claims for i in c.evidence_ids}),
        claims=all_claims), unsupported
