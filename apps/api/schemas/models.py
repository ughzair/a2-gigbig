"""Request and response models (the typed API contract)."""
from typing import Any, Literal

from pydantic import BaseModel, Field


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=8, max_length=100)


class Register(Credentials):
    persona: Literal["ai_engineer", "web_developer", "data_analyst"]


class Profile(BaseModel):
    name: str
    hourly_rate: float = Field(gt=0)
    min_budget: float = Field(ge=0)
    weekly_connects: int = Field(ge=0)


class Settings(BaseModel):
    profile: Profile
    autonomy: Literal["ask", "auto_skip"]
    searches: list[str]
    marketplace: Literal["gigsim", "upwork"]
    onboarded: bool


class Me(BaseModel):
    id: str
    email: str
    persona: str
    settings: Settings
    connects: int | None = None


class Session(BaseModel):
    token: str
    user: Me


class JobCard(BaseModel):
    job_id: str
    title: str
    status: str
    action: str = ""
    fit: float | None = None
    risk: float | None = None
    flags: list[str] = []
    price: float | None = None
    connects: int | None = None
    budget: float | None = None
    pipeline: str = ""


class JobDetail(BaseModel):
    job_id: str
    status: str
    data: dict[str, Any]


class Decision(BaseModel):
    action: Literal["approve", "edit", "reject"]
    cover_letter: str = ""
    reason: str = ""


class MessageDecision(BaseModel):
    action: Literal["approve", "reject"]
    text: str = ""
    slot: str = ""


class Status(BaseModel):
    status: str


class Health(BaseModel):
    ok: bool
    marketplace: str
    model_profile: str
    llm: bool
    rag_variant: str


class Thread(BaseModel):
    proposal_id: str
    status: str
    data: dict[str, Any]


class Memory(BaseModel):
    style: list[dict[str, Any]]
    outcomes: list[dict[str, Any]]


class Analytics(BaseModel):
    funnel: dict[str, int]
    by_category: list[dict[str, Any]]
    connects_spent: int
    rejections: list[dict[str, Any]]
    p95_seconds: float
    avg_tokens: float
    jobs: int


class Event(BaseModel):
    seq: int
    node: str
    summary: str = ""
    tool: str = ""
    result: str = ""
    ms: int = 0
    tokens: int = 0
    elapsed: float = 0


class Paragraph(BaseModel):
    text: str
