"""Bid graph (one thread per job): parallel analysis, bounded critique, human approval."""
from __future__ import annotations

import json

from langgraph.graph import END, START, StateGraph
from langgraph.store.base import BaseStore
from langgraph.types import Command, RetryPolicy, Send, interrupt

from agent.handoffs import ProposalDraft
from agent.marketplace_port import MarketplaceUnavailable
from agent.mcp_client import ToolGateway
from agent.memory import promotion_rules
from agent.memory import store as memory
from agent.nodes import (
    analyst,
    compliance,
    critic,
    decision,
    matcher,
    pricing,
    risk,
    verifier,
    writer,
)
from agent.settings import config
from agent.state import BidState
from mcp_servers.common import approval_token


def account(state) -> str:
    return f"{state['persona']}:{state['user_id']}"


def _log(node: str, summary: str, extra: list | None = None) -> dict:
    return {"trace": [*(extra or []), {"node": node, "summary": summary}], "steps": 1}


def intake(state: BidState):
    return {"revisions": 0, "status": "analysing",
            **_log("scout", f"received {state['job']['job_id']}")}


def fan_out(state: BidState):
    return [Send(n, state) for n in ("job_analyst", "risk_assessor", "fit_matcher")]


def job_analyst(state: BidState):
    spec = analyst.analyse_text(state["job"])
    return {"job_spec": spec.model_dump(),
            **_log("job_analyst", f"{len(spec.requirements)} requirements")}


async def risk_assessor(state: BidState):
    calls: list = []
    tools = ToolGateway("risk_assessor", calls)
    client = await tools.call("marketplace", "get_client_history",
                              {"client_id": state["job"]["client_id"]})
    report = risk.assess(state["job"], client)
    return {"risk_report": report.model_dump(),
            **_log("risk_assessor", f"risk {report.score}", calls)}


async def fit_matcher(state: BidState):
    calls: list = []
    report, evidence = await matcher.match(state["job"],
                                           f"{state['persona']}@{state['user_id']}",
                                           ToolGateway("fit_matcher", calls))
    return {"fit_report": report.model_dump(), "evidence": evidence,
            **_log("fit_matcher", f"fit {report.score}", calls)}


def decide(state: BidState):
    choice = decision.decide(state["job"], state["risk_report"], state["fit_report"],
                             state["profile"])
    status = {"bid": "drafting", "watch": "watch", "skip": "skipped"}[choice.action]
    return {"decision": choice.model_dump(), "status": status,
            **_log("decision", f"{choice.action}: {choice.reasons[0]}")}


async def price(state: BidState):
    calls: list = []
    tools = ToolGateway("pricing", calls)
    market = await tools.call("marketplace", "get_market_stats",
                              {"skills": state["job_spec"]["required_skills"]})
    quote = pricing.quote(state["job"], state["profile"], market, state["fit_report"]["score"])
    balance = await tools.call("marketplace", "get_connects_balance",
                               {"account_id": account(state)})
    budget = state["profile"].get("weekly_connects", balance["connects"])
    over = quote.connects > balance["connects"] or balance["spent"] + quote.connects > budget
    if over:
        quote.worth_connects = False
    update = {"price_quote": quote.model_dump(),
              **_log("pricing", f"${quote.amount:.0f}, {quote.connects} Connects", calls)}
    if not quote.worth_connects:
        update |= {"status": "watch", "decision": {
            "action": "watch", "reasons": [
                "This bid would exceed your Connects budget." if over else
                "Connects cost is not worth the expected value."]}}
    return update


async def write(state: BidState, *, store: BaseStore):
    rules = await memory.style_rules(store, state["user_id"])
    skills = state["job_spec"]["required_skills"]
    wins = await memory.outcomes(store, state["user_id"], skills[0] if skills else "")
    feedback = state.get("critique", {}).get("reasons", [])
    data, tokens = writer.write(state["job"], state["fit_report"]["matched_skills"],
                                state["evidence"], [r["text"] for r in rules], feedback,
                                [w["opening"] for w in wins[:3]])
    data["cover_letter"] = promotion_rules.apply_style(data["cover_letter"],
                                                       [r["rule"] for r in rules])
    return {"raw_draft": data, "tokens": tokens,
            **_log("proposal_writer", f"drafted with {data['source']}")}


def verify_claims(state: BidState):
    draft, unsupported = verifier.verify_draft(state["job"]["job_id"], state["raw_draft"],
                                               state["evidence"])
    first = state.get("unsupported_before")
    return {"draft": draft.model_dump(),
            "unsupported_before": unsupported if first is None else first,
            **_log("claim_verifier", f"removed {unsupported} unsupported claims")}


def review(state: BidState):
    result, tokens = critic.critique(state["job"], ProposalDraft(**state["draft"]))
    revisions = state["revisions"] + (0 if result.approve else 1)
    return {"critique": result.model_dump(), "revisions": revisions, "tokens": tokens,
            **_log("critic", "approved" if result.approve else "; ".join(result.reasons))}


def after_review(state: BidState):
    budgets = config()["budgets"]
    if state["tokens"] > budgets["max_tokens_per_job"] or state["steps"] > budgets[
            "max_graph_steps"]:
        return "needs_attention"
    if not state["critique"]["approve"] and state["revisions"] <= budgets["max_revisions"]:
        return "proposal_writer"
    return "compliance_guard"


def needs_attention(state: BidState):
    return {"status": "needs_attention",
            **_log("budget", "step or token budget exceeded")}


def guard(state: BidState):
    clean, verdict = compliance.enforce(state["draft"]["cover_letter"])
    answers = [compliance.enforce(a, min_words=1)[0] for a in state["draft"]["screening_answers"]]
    draft = state["draft"] | {"cover_letter": clean, "screening_answers": answers}
    return {"draft": draft, "compliance": verdict.model_dump(),
            "status": "awaiting_approval" if verdict.allowed else "blocked",
            **_log("compliance_guard", "; ".join(verdict.reasons) or "passed")}


def _payload(state) -> dict:
    d, q = state["draft"], state["price_quote"]
    return {"account": account(state), "job_id": state["job"]["job_id"],
            "cover_letter": d["cover_letter"], "price": float(q["amount"]),
            "connects": q["connects"], "screening_answers": d["screening_answers"]}


def _tool_args(state) -> dict:
    payload = _payload(state)
    return {**{k: v for k, v in payload.items() if k != "account"},
            "account_id": payload["account"], "trace_id": state.get("trace_id", ""),
            "idempotency_key": f"{state['user_id']}:{state['job']['job_id']}:submit"}


async def dry_run(state: BidState):
    calls: list = []
    preview = await ToolGateway("submitter", calls).call(
        "marketplace", "create_proposal_draft", _tool_args(state))
    return {"preview": preview, **_log("dry_run", f"costs {preview['connects_cost']}", calls)}


def approval(state: BidState):
    # Nothing with side effects before interrupt(): this node runs again on resume.
    answer = interrupt({
        "kind": "proposal", "draft": state["draft"], "evidence": state["evidence"],
        "risk_report": state["risk_report"], "price_quote": state["price_quote"],
        "critique": state["critique"], "compliance": state["compliance"],
        "preview": state["preview"]})
    return {"approval": answer, **_log("human", answer["action"])}


async def apply_approval(state: BidState, *, store: BaseStore):
    answer = state["approval"]
    if answer["action"] == "reject":
        return Command(goto=END, update={"status": "rejected",
                                         **_log("rejected", answer.get("reason", ""))})
    if answer["action"] == "edit":
        before = state["draft"]["cover_letter"]
        promoted = await memory.record_edit(store, state["user_id"], before,
                                            answer["cover_letter"])
        # An edited draft goes back through Compliance and is shown to the user again.
        return Command(goto="compliance_guard", update={
            "draft": state["draft"] | {"cover_letter": answer["cover_letter"]},
            **_log("edit", f"diff saved; promoted rules: {promoted or 'none'}")})
    return Command(goto="submit")


async def submit(state: BidState):
    calls: list = []
    args = _tool_args(state)
    args["approval"] = approval_token(account(state), "submit_proposal",
                                      json.dumps(_payload(state), sort_keys=True))
    result = await ToolGateway("submitter", calls).call("marketplace", "submit_proposal", args)
    return {"status": "submitted", "outcome": {"proposal_id": result["id"],
                                               "replayed": result["replayed"]},
            **_log("submit", result["id"], calls)}


def build_bid_graph(checkpointer=None, store=None):
    g = StateGraph(BidState)
    retry = RetryPolicy(max_attempts=3,
                        retry_on=lambda e: not isinstance(e, (MarketplaceUnavailable, ValueError,
                                                              PermissionError)))
    nodes = {
        "intake": intake, "job_analyst": job_analyst, "risk_assessor": risk_assessor,
        "fit_matcher": fit_matcher, "decision": decide, "pricing_strategist": price,
        "proposal_writer": write, "claim_verifier": verify_claims, "critic": review,
        "compliance_guard": guard, "dry_run": dry_run, "approval": approval,
        "submit": submit, "needs_attention": needs_attention,
    }
    for name, fn in nodes.items():
        g.add_node(name, fn, retry_policy=retry)
    g.add_node("apply_approval", apply_approval, destinations=("compliance_guard", "submit", END))
    g.add_edge(START, "intake")
    g.add_conditional_edges("intake", fan_out, ["job_analyst", "risk_assessor", "fit_matcher"])
    g.add_edge(["job_analyst", "risk_assessor", "fit_matcher"], "decision")
    g.add_conditional_edges("decision", lambda s: "pricing_strategist"
                            if s["decision"]["action"] == "bid" else END,
                            ["pricing_strategist", END])
    g.add_conditional_edges("pricing_strategist", lambda s: "proposal_writer"
                            if s["decision"]["action"] == "bid" else END,
                            ["proposal_writer", END])
    g.add_edge("proposal_writer", "claim_verifier")
    g.add_edge("claim_verifier", "critic")
    g.add_conditional_edges("critic", after_review,
                            ["proposal_writer", "compliance_guard", "needs_attention"])
    g.add_conditional_edges("compliance_guard", lambda s: "dry_run"
                            if s["compliance"]["allowed"] else END, ["dry_run", END])
    g.add_edge("dry_run", "approval")
    g.add_edge("approval", "apply_approval")
    g.add_edge("submit", END)
    g.add_edge("needs_attention", END)
    return g.compile(checkpointer=checkpointer, store=store)
