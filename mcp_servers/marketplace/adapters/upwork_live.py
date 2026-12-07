"""Live adapter for the official Upwork MCP server (Streamable HTTP, OAuth 2.1).

NOT TESTED against a real account. Upwork tool names are discovered at run time and mapped
through UPWORK_TOOL_MAP, so a renamed tool is a configuration change. Writes create drafts
only; the user confirms them on Upwork. No scraping, no cookies, no browser automation.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from cryptography.fernet import Fernet

from agent.marketplace_port import MarketplaceUnavailable

URL = "https://mcp.upwork.com/mcp"
DEFAULT_MAP = {
    "search_jobs": "search_jobs", "get_job": "get_job_details",
    "get_client_history": "get_client_details", "get_connects_balance": "get_connects_balance",
    "list_messages": "list_messages", "list_proposals": "list_proposals",
    "submit_proposal": "create_proposal_draft", "send_message": "create_message_draft",
}


class EncryptedTokenStore:
    """OAuth tokens encrypted at rest with a key from TOKEN_ENCRYPTION_KEY."""

    def __init__(self, user_id: str, root: str = "logs/tokens"):
        self.path = Path(root) / f"{user_id}.bin"

    def _fernet(self) -> Fernet:
        return Fernet(os.environ["TOKEN_ENCRYPTION_KEY"].encode())

    def save(self, token: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(self._fernet().encrypt(json.dumps(token).encode()))

    def load(self) -> dict | None:
        if not self.path.exists():
            return None
        return json.loads(self._fernet().decrypt(self.path.read_bytes()))


class UpworkAdapter:
    def __init__(self, user_id: str = "default"):
        self.store = EncryptedTokenStore(user_id)
        self.tool_map = DEFAULT_MAP | json.loads(os.getenv("UPWORK_TOOL_MAP", "{}"))

    async def _call(self, operation: str, arguments: dict):
        from langchain_mcp_adapters.client import MultiServerMCPClient

        token = self.store.load()
        if not token:
            raise MarketplaceUnavailable("Upwork is not connected: complete OAuth first")
        client = MultiServerMCPClient({"upwork": {
            "transport": "streamable_http", "url": URL,
            "headers": {"Authorization": f"Bearer {token['access_token']}"}}})
        tools = {t.name: t for t in await client.get_tools()}
        name = self.tool_map[operation]
        if name not in tools:
            raise MarketplaceUnavailable(
                f"Upwork has no tool '{name}'. Available: {sorted(tools)}. Set UPWORK_TOOL_MAP.")
        result = await tools[name].ainvoke(arguments)
        return json.loads(result) if isinstance(result, str) else result

    async def search_jobs(self, account, query="", limit=20):
        return await self._call("search_jobs", {"query": query, "limit": limit})

    async def get_job(self, job_id):
        return await self._call("get_job", {"job_id": job_id})

    async def get_client_history(self, client_id):
        return await self._call("get_client_history", {"client_id": client_id})

    async def get_connects_balance(self, account):
        return await self._call("get_connects_balance", {})

    async def list_messages(self, account):
        return await self._call("list_messages", {})

    async def list_proposals(self, account):
        return await self._call("list_proposals", {})

    async def submit_proposal(self, payload, idempotency_key):
        return await self._call("submit_proposal", payload)

    async def send_message(self, payload, idempotency_key):
        return await self._call("send_message", payload)
