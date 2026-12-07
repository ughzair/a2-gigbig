"""Conversation graph (one thread per client conversation): classify, draft, approve, send."""
from __future__ import annotations

import hashlib
import json

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from agent.mcp_client import ToolGateway
from agent.nodes import compliance, liaison
from agent.state import ConversationState
from mcp_servers.common import approval_token


def _account(state) -> str:
    return f"{state['persona']}:{state['user_id']}"


async def read(state: ConversationState):
    calls: list = []
    slots = await ToolGateway("client_liaison", calls).call(
        "workspace", "free_slots", {"account_id": _account(state), "count": 3})
    return {"slots": slots["slots"], "trace": [*calls, {"node": "read", "summary": "read"}]}


def draft(state: ConversationState):
    intent, reply, tokens = liaison.draft_reply(state["job"], state["messages"], state["slots"])
    return {"intent": intent, "reply": reply, "tokens": tokens, "status": "awaiting_approval",
            "trace": [{"node": "client_liaison", "summary": f"intent {intent}"}]}


def approval(state: ConversationState):
    answer = interrupt({"kind": "message", "intent": state["intent"], "reply": state["reply"],
                        "slots": state["slots"], "messages": state["messages"]})
    return {"approval": answer}


async def send(state: ConversationState):
    answer = state["approval"]
    if answer["action"] == "reject":
        return {"status": "rejected", "trace": [{"node": "human", "summary": "rejected"}]}
    text, _ = compliance.enforce(answer.get("text") or state["reply"], min_words=1)
    if not text:
        return {"status": "blocked", "trace": [{"node": "compliance", "summary": "blocked"}]}
    payload = {"account": _account(state), "proposal_id": state["proposal_id"], "text": text}
    calls: list = []
    tools = ToolGateway("client_liaison", calls)
    key = f"{state['proposal_id']}:{hashlib.sha1(state['messages'][-1]['id'].encode()).hexdigest()}"
    await tools.call("marketplace", "send_message", {
        "account_id": payload["account"], "proposal_id": payload["proposal_id"], "text": text,
        "idempotency_key": key, "trace_id": state.get("trace_id", ""),
        "approval": approval_token(payload["account"], "send_message",
                                   json.dumps(payload, sort_keys=True))})
    if answer.get("slot"):
        await tools.call("workspace", "create_interview_hold", {
            "account_id": payload["account"], "start": answer["slot"],
            "title": f"Interview: {state['job'].get('title', '')}", "idempotency_key": key})
    return {"status": "sent", "reply": text,
            "trace": [*calls, {"node": "send", "summary": "sent after approval"}]}


def build_conversation_graph(checkpointer=None, store=None):
    g = StateGraph(ConversationState)
    for name, fn in [("read", read), ("client_liaison", draft), ("approval", approval),
                     ("send", send)]:
        g.add_node(name, fn)
    g.add_edge(START, "read")
    g.add_edge("read", "client_liaison")
    g.add_edge("client_liaison", "approval")
    g.add_edge("approval", "send")
    g.add_edge("send", END)
    return g.compile(checkpointer=checkpointer, store=store)
