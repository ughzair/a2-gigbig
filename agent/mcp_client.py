"""MCP client used by the agents: per-agent allowlists, timeouts, retries and degraded mode.

transport 'memory' connects to the servers in-process (tests, evals, single container);
transport 'http' connects over Streamable HTTP with a bearer token (docker compose).
"""
from __future__ import annotations

import asyncio
import importlib
import json
import os
import time
from datetime import timedelta

from agent.guardrails import mask
from agent.marketplace_port import MarketplaceUnavailable

ALLOWLIST: dict[str, set[str]] = {
    "scout": {"marketplace.search_jobs"},
    "analyst": set(),
    "risk_assessor": {"marketplace.get_client_history"},
    "fit_matcher": {"portfolio.search_evidence", "portfolio.list_skills"},
    "pricing": {"marketplace.get_market_stats", "marketplace.get_connects_balance"},
    "writer": {"portfolio.get_case_study", "portfolio.search_evidence"},
    "critic": {"portfolio.get_case_study"},
    "compliance": set(),
    "client_liaison": {"marketplace.list_messages", "marketplace.send_message",
                       "workspace.free_slots", "workspace.create_interview_hold",
                       "workspace.create_email_draft"},
    "submitter": {"marketplace.create_proposal_draft", "marketplace.submit_proposal"},
    "api": {"marketplace.list_proposals", "marketplace.list_messages",
            "marketplace.get_connects_balance", "portfolio.get_case_study"},
}
URLS = {"portfolio": ("PORTFOLIO_MCP_URL", "http://localhost:8101/mcp"),
        "marketplace": ("MARKETPLACE_MCP_URL", "http://localhost:8102/mcp"),
        "workspace": ("WORKSPACE_MCP_URL", "http://localhost:8103/mcp")}


class ToolError(RuntimeError):
    pass


class ToolGateway:
    def __init__(self, agent: str, trace: list | None = None, timeout: float = 90):
        self.agent, self.timeout = agent, timeout
        self.trace = trace if trace is not None else []

    async def call(self, server: str, tool: str, arguments: dict) -> dict:
        name = f"{server}.{tool}"
        if name not in ALLOWLIST[self.agent]:
            raise PermissionError(f"{self.agent} may not call {name}")
        started, error = time.perf_counter(), ""
        for attempt in range(3):
            try:
                result = await asyncio.wait_for(self._invoke(server, tool, arguments),
                                                self.timeout)
                self._record(name, arguments, "ok", started)
                return result
            except ToolError as exc:
                error = str(exc)
                if "unavailable" not in error:
                    self._record(name, arguments, error, started)
                    raise
            except Exception as exc:  # transport failure or timeout
                error = f"{type(exc).__name__}: {exc}"
            await asyncio.sleep(0.2 * 2**attempt)
        self._record(name, arguments, error, started)
        if server == "marketplace":
            raise MarketplaceUnavailable(error)
        raise ToolError(error)

    def _record(self, name, arguments, result, started):
        self.trace.append(mask({"node": self.agent, "tool": name, "arguments": arguments,
                                "result": result[:200],
                                "ms": round((time.perf_counter() - started) * 1000)}))

    async def _invoke(self, server: str, tool: str, arguments: dict) -> dict:
        if os.getenv("MCP_TRANSPORT_CLIENT", "memory") == "memory":
            from mcp.shared.memory import create_connected_server_and_client_session

            module = importlib.import_module(f"mcp_servers.{server}.server")
            async with create_connected_server_and_client_session(
                    module.mcp._mcp_server,
                    read_timeout_seconds=timedelta(seconds=self.timeout)) as session:
                result = await session.call_tool(tool, arguments)
            return _parse(result)  # outside the session, so ToolError is not wrapped
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        env, default = URLS[server]
        headers = {"Authorization": f"Bearer {os.getenv('MCP_BEARER_TOKEN', 'dev-mcp-token')}"}
        async with streamablehttp_client(os.getenv(env, default), headers=headers) as (r, w, _):
            async with ClientSession(r, w) as session:
                await session.initialize()
                result = await session.call_tool(tool, arguments)
        return _parse(result)


def _parse(result) -> dict:
    text = result.content[0].text if result.content else ""
    if result.isError:
        raise ToolError(text)
    return result.structuredContent if result.structuredContent is not None else json.loads(text)
