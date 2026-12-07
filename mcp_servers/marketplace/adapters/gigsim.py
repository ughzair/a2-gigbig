"""GigSim adapter: bounded retries with backoff on 429 and 5xx."""
from __future__ import annotations

import asyncio
import os

import httpx

from agent.marketplace_port import MarketplaceUnavailable


class GigSimAdapter:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.transport = transport

    async def _request(self, method: str, path: str, **kw):
        base = os.getenv("GIGSIM_BASE_URL", "http://localhost:8081")
        headers = {"Authorization": f"Bearer {os.getenv('GIGSIM_API_TOKEN', 'dev-gigsim-token')}",
                   **kw.pop("headers", {})}
        last = "unreachable"
        for attempt in range(4):
            try:
                async with httpx.AsyncClient(base_url=base, timeout=10,
                                             transport=self.transport) as client:
                    r = await client.request(method, path, headers=headers, **kw)
            except httpx.TransportError as exc:
                last = type(exc).__name__
            else:
                if r.status_code < 400:
                    return r.json()
                if r.status_code != 429 and r.status_code < 500:
                    raise ValueError(f"marketplace rejected the request: {r.status_code} "
                                     f"{r.json().get('detail')}")
                last = str(r.status_code)
            await asyncio.sleep(0.3 * 2**attempt)  # writes are safe: they carry a key
        raise MarketplaceUnavailable(f"marketplace unavailable ({last})")

    async def search_jobs(self, account, query="", limit=20):
        return (await self._request("GET", "/jobs", params={
            "account": account, "query": query, "limit": limit}))["jobs"]

    async def get_job(self, job_id):
        return await self._request("GET", f"/jobs/{job_id}")

    async def get_client_history(self, client_id):
        return await self._request("GET", f"/clients/{client_id}")

    async def get_connects_balance(self, account):
        return await self._request("GET", f"/accounts/{account}")

    async def list_messages(self, account):
        return (await self._request("GET", "/messages", params={"account": account}))["threads"]

    async def list_proposals(self, account):
        return (await self._request("GET", "/proposals", params={"account": account}))["proposals"]

    async def submit_proposal(self, payload, idempotency_key):
        return await self._request("POST", "/proposals", json=payload,
                                   headers={"Idempotency-Key": idempotency_key})

    async def send_message(self, payload, idempotency_key):
        return await self._request("POST", "/messages", json=payload,
                                   headers={"Idempotency-Key": idempotency_key})
