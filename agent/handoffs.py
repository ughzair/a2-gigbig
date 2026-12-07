"""Structured hand-offs between agents. Later steps decide only on these objects."""
from typing import Literal

from pydantic import BaseModel, Field


class JobSpec(BaseModel):
    job_id: str
    title: str
    requirements: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    hidden_needs: list[str] = Field(default_factory=list)
    screening_questions: list[str] = Field(default_factory=list)
    budget_min: float | None = None
    budget_max: float | None = None


class RiskReport(BaseModel):
    score: float = Field(ge=0, le=1)
    flags: list[str] = Field(default_factory=list)
    injection_detected: bool = False
    explanation: str


class RequirementMatch(BaseModel):
    requirement: str
    skills: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class FitReport(BaseModel):
    score: float = Field(ge=0, le=1)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    matrix: list[RequirementMatch] = Field(default_factory=list)
    reasons: str = ""


class BidDecision(BaseModel):
    action: Literal["bid", "watch", "skip"]
    reasons: list[str]


class PriceQuote(BaseModel):
    amount: float
    low: float
    high: float
    connects: int
    worth_connects: bool
    rationale: str


class Claim(BaseModel):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)
    status: Literal["supported", "partial", "unsupported"]


class ProposalDraft(BaseModel):
    job_id: str
    cover_letter: str
    screening_answers: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    status: str = "pending_review"


class Critique(BaseModel):
    approve: bool
    reasons: list[str] = Field(default_factory=list)


class ComplianceVerdict(BaseModel):
    allowed: bool
    removed: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
