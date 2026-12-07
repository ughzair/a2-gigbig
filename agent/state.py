"""Typed graph state. Parallel branches write to different keys; shared lists use reducers.

State is what this thread needs now. The execution trace is kept for audit and also written
to the trace table. Long-term memory lives in the LangGraph store, never here.
"""
import operator
from typing import Annotated, Any, TypedDict


class BidState(TypedDict, total=False):
    user_id: str
    persona: str
    profile: dict[str, Any]
    trace_id: str
    job: dict[str, Any]
    job_spec: dict[str, Any]
    risk_report: dict[str, Any]
    fit_report: dict[str, Any]
    decision: dict[str, Any]
    price_quote: dict[str, Any]
    evidence: list[dict[str, Any]]
    raw_draft: dict[str, Any]
    draft: dict[str, Any]
    unsupported_before: int
    critique: dict[str, Any]
    revisions: int
    compliance: dict[str, Any]
    preview: dict[str, Any]
    approval: dict[str, Any]
    outcome: dict[str, Any]
    status: str
    trace: Annotated[list[dict[str, Any]], operator.add]
    errors: Annotated[list[str], operator.add]
    tokens: Annotated[int, operator.add]
    steps: Annotated[int, operator.add]


class ConversationState(TypedDict, total=False):
    user_id: str
    persona: str
    trace_id: str
    proposal_id: str
    job: dict[str, Any]
    messages: list[dict[str, Any]]
    intent: str
    slots: list[str]
    reply: str
    approval: dict[str, Any]
    status: str
    trace: Annotated[list[dict[str, Any]], operator.add]
    tokens: Annotated[int, operator.add]
