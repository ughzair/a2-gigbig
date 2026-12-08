"""Servers exercised through an in-memory MCP client."""
import json

import pytest
from mcp.shared.memory import create_connected_server_and_client_session as connect

from agent.mcp_client import ToolError, ToolGateway
from mcp_servers.common import approval_token
from mcp_servers.marketplace import server as marketplace
from mcp_servers.portfolio import server as portfolio


async def test_portfolio_tools_resources_and_prompts(world):
    async with connect(portfolio.mcp._mcp_server) as s:
        found = (await s.call_tool("search_evidence", {
            "requirement": "background task queue", "k": 3})).structuredContent["items"]
        assert found and {"type", "source", "date", "outcome"} <= set(found[0])
        full = await s.read_resource(f"portfolio://case/{found[0]['id']}")
        assert full.contents[0].text
        assert (await s.list_prompts()).prompts
        assert all(t.annotations.readOnlyHint for t in (await s.list_tools()).tools)


async def test_submit_needs_approval_and_is_idempotent(world):
    from gigsim.app import STREAM

    args = {"account_id": "ai_engineer:u1", "job_id": STREAM["ai_engineer"][0]["job_id"],
            "cover_letter": "A cover letter long enough to pass the schema check here.",
            "price": 500.0, "connects": 6, "idempotency_key": "u1:job:submit",
            "screening_answers": []}
    gateway = ToolGateway("submitter")
    with pytest.raises(ToolError, match="not approved"):
        await gateway.call("marketplace", "submit_proposal", args)
    payload = {"account": args["account_id"]} | {
        k: args[k] for k in ("job_id", "cover_letter", "price", "connects", "screening_answers")}
    args["approval"] = approval_token(args["account_id"], "submit_proposal",
                                      json.dumps(payload, sort_keys=True))
    first = await gateway.call("marketplace", "submit_proposal", args)
    second = await gateway.call("marketplace", "submit_proposal", args)
    assert first["id"] == second["id"] and second["replayed"]
    async with connect(marketplace.mcp._mcp_server) as s:
        balance = (await s.call_tool("get_connects_balance",
                                     {"account_id": "ai_engineer:u1"})).structuredContent
    assert balance["spent"] == 6
    assert "submit_proposal" in (world / "audit.jsonl").read_text()


async def test_agents_only_get_their_own_tools(world):
    with pytest.raises(PermissionError):
        await ToolGateway("fit_matcher").call("marketplace", "submit_proposal", {})


async def test_portfolio_works_on_a_users_own_folder(world, tmp_path, monkeypatch):
    folder = tmp_path / "mine"
    folder.mkdir()
    (folder / "shop.md").write_text("I used Django and Stripe to build a shop checkout.")
    monkeypatch.setenv("PORTFOLIO_PERSONA", "my_profile")
    monkeypatch.setenv("PORTFOLIO_DIR", str(folder))
    async with connect(portfolio.mcp._mcp_server) as s:
        skills = (await s.call_tool("list_skills", {})).structuredContent["skills"]
        found = (await s.call_tool("search_evidence",
                                   {"requirement": "payments"})).structuredContent["items"]
    assert {"Django", "Stripe"} <= set(skills) and found[0]["title"] == "shop"
