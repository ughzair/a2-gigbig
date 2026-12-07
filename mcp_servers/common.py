"""Shared MCP server plumbing: bearer auth, rate limiting, audit log, approval tokens."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from agent.guardrails import mask


def secret() -> bytes:
    return os.getenv("APP_SECRET_KEY", "local-dev-only-change-me").encode()


def approval_token(account: str, action: str, content: str) -> str:
    """Signed by the approval step only. Binds one approval to one exact payload."""
    message = f"{account}|{action}|{hashlib.sha256(content.encode()).hexdigest()}"
    return hmac.new(secret(), message.encode(), hashlib.sha256).hexdigest()


def audit(user: str, tool: str, arguments: dict, result: str, trace_id: str) -> None:
    path = Path(os.getenv("AUDIT_LOG", "logs/audit.jsonl"))
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"at": time.time(), "user": user, "tool": tool, "arguments": mask(arguments),
           "result": mask(result)[:300], "trace_id": trace_id}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, deque] = defaultdict(deque)

    def check(self, user: str) -> None:
        now, window = time.time(), self.hits[user]
        while window and window[0] < now - 60:
            window.popleft()
        if len(window) >= self.per_minute:
            raise ValueError("rate limit: try again in a minute")
        window.append(now)


def serve(mcp, default_port: int) -> None:
    """stdio for desktop hosts, or Streamable HTTP with bearer-token auth."""
    if os.getenv("MCP_TRANSPORT", "stdio") == "stdio":
        mcp.run()
        return
    import uvicorn
    from mcp.server.transport_security import TransportSecuritySettings
    from starlette.responses import JSONResponse

    # Keep DNS rebinding protection on, but accept the compose service names.
    hosts = os.getenv("MCP_ALLOWED_HOSTS", "localhost:*,127.0.0.1:*,portfolio-mcp:*,"
                      "marketplace-mcp:*,workspace-mcp:*")
    mcp.settings.transport_security = TransportSecuritySettings(allowed_hosts=hosts.split(","))
    inner = mcp.streamable_http_app()
    expected = f"Bearer {os.getenv('MCP_BEARER_TOKEN', 'dev-mcp-token')}".encode()

    async def app(scope, receive, send):
        if scope["type"] == "http" and dict(scope["headers"]).get(b"authorization") != expected:
            await JSONResponse({"error": "unauthorised"}, 401)(scope, receive, send)
            return
        await inner(scope, receive, send)

    uvicorn.run(app, host=os.getenv("MCP_HOST", "127.0.0.1"),
                port=int(os.getenv("MCP_PORT", default_port)), log_level="warning")
