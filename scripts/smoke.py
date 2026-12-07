"""In-process end-to-end check: GigSim app -> MCP servers -> bid graph -> approval -> submit."""
import asyncio
import json
import os
import sys
import tempfile

import httpx

tmp = tempfile.mkdtemp()
os.environ |= {"GIGSIM_STATE": f"{tmp}/g.json", "STATE_DIR": tmp, "GIGSIM_ERROR_RATE": "0",
               "AUDIT_LOG": f"{tmp}/a.jsonl", "WORKSPACE_STATE": f"{tmp}/w.json"}
os.environ.setdefault("MODEL_PROFILE", "offline")
sys.path.insert(0, ".")

from langgraph.types import Command  # noqa: E402

from agent.graphs.bid_graph import build_bid_graph  # noqa: E402
from agent.persistence import persistence  # noqa: E402
from gigsim.app import STREAM, app  # noqa: E402
from gigsim.taxonomy import PERSONAS  # noqa: E402
from mcp_servers.marketplace import server  # noqa: E402
from mcp_servers.marketplace.adapters.gigsim import GigSimAdapter  # noqa: E402

server._adapter = GigSimAdapter(httpx.ASGITransport(app=app))


async def main():
    async with persistence() as (saver, store):
        graph = build_bid_graph(saver, store)
        shown = 0
        for job in STREAM["ai_engineer"]:
            cfg = {"configurable": {"thread_id": job["job_id"]}}
            out = await graph.ainvoke({"user_id": "u1", "persona": "ai_engineer",
                                       "profile": PERSONAS["ai_engineer"], "job": job}, cfg)
            print(job["job_id"], out["decision"]["action"], out["status"],
                  out["decision"]["reasons"][0][:90])
            if "__interrupt__" in out:
                done = await graph.ainvoke(Command(resume={"action": "approve"}), cfg)
                print(json.dumps(done["draft"]["cover_letter"])[:700])
                print("->", done["status"], done["outcome"], "tokens", done["tokens"],
                      "unsupported", done["unsupported_before"])
                shown += 1
                if shown == int(sys.argv[1] if len(sys.argv) > 1 else 1):
                    break


asyncio.run(main())
