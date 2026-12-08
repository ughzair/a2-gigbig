"""List a job's checkpoints, or replay it from one of them.

Usage: python scripts/replay.py <user_id>:<job_id>           (list)
       python scripts/replay.py <user_id>:<job_id> <node>    (re-run from before that node)
Replaying stops at the approval interrupt, so nothing can be sent without a new approval.
"""
import asyncio
import sys

sys.path.insert(0, ".")

from agent.graphs.bid_graph import build_bid_graph  # noqa: E402
from agent.persistence import persistence  # noqa: E402


async def main(thread: str, node: str = ""):
    async with persistence() as (saver, store):
        graph = build_bid_graph(saver, store)
        config = {"configurable": {"thread_id": thread}}
        history = [s async for s in graph.aget_state_history(config)]
        if not history:
            sys.exit("no checkpoints for this thread")
        if not node:
            for s in reversed(history):
                print(s.metadata.get("step"), "next:", ", ".join(s.next) or "(end)")
            return
        if node == "submit":
            sys.exit("replaying the write itself is not allowed")
        chosen = next((s for s in history if node in s.next), None)
        if not chosen:
            sys.exit(f"no checkpoint just before {node}")
        async for update in graph.astream(None, chosen.config, stream_mode="updates"):
            for name, value in update.items():
                rows = value.get("trace", []) if isinstance(value, dict) else []
                print(name, [r.get("summary") or r.get("tool") for r in rows])


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:3]))
