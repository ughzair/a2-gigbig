"""R&D question A: does tool granularity change which tool and arguments a model picks?

40 tasks with one known correct call each, three tool sets, first call only.
"""
import json
import os
import time

import httpx

from agent.settings import config
from evals.runners.common import save

MODEL = "openai/gpt-oss-20b"
P = config()["models"]["profiles"]["open"]


def tasks():
    """(instruction, operation, required argument values)"""
    out = []
    for i, word in enumerate(["python", "shopify", "power bi", "react", "forecasting"]):
        out.append((f"Look for open jobs that mention {word}.", "search_jobs", {"query": word}))
        out.append((f"Open the job with id J-{100 + i} and show me the full post.", "get_job",
                    {"job_id": f"J-{100 + i}"}))
        out.append((f"Before bidding, check the track record of client C-{200 + i}.",
                    "client_history", {"client_id": f"C-{200 + i}"}))
        out.append((f"Find proof in my portfolio that I have worked with {word}.",
                    "search_evidence", {"requirement": word}))
        out.append((f"Load the full portfolio item p-{300 + i}.", "get_item",
                    {"id": f"p-{300 + i}"}))
    for text in ["How many Connects do I have left?", "Can I still afford to bid this week?",
                 "Show my remaining Connects."]:
        out.append((text + " My account is acct-1.", "balance", {"account_id": "acct-1"}))
    for text in ["Which skills can my portfolio back up?", "List what I can claim.",
                 "What are my evidenced skills?"]:
        out.append((text, "list_skills", {}))
    for text in ["Have any clients written to me?", "Check my client inbox.",
                 "Are there new client messages?"]:
        out.append((text + " My account is acct-1.", "list_messages", {"account_id": "acct-1"}))
    for text in ["When am I free for an interview?", "Suggest interview times.",
                 "Get open calendar slots."]:
        out.append((text + " My account is acct-1.", "free_slots", {"account_id": "acct-1"}))
    for i in range(3):
        out.append((f"What do projects needing dbt usually pay per hour? (query {i + 1})",
                    "market_stats", {"skills": "dbt"}))
    return out


def fn(name, description, props=None, required=None):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": props or {},
                           "required": required or list(props or {})}}}


S = {"type": "string"}
LIST = {"type": "array", "items": S}
OPS = {  # operation -> (argument props, server, terse description, rewritten description)
    "search_jobs": ({"query": S}, "marketplace", "Search jobs.",
                    "Discover open job posts by keyword. Not for reading one known job."),
    "get_job": ({"job_id": S}, "marketplace", "Get job.",
                "Read one job post when you already have its id."),
    "client_history": ({"client_id": S}, "marketplace", "Client info.",
                       "Check a client's payment verification, hires and rating before bidding."),
    "balance": ({"account_id": S}, "marketplace", "Balance.",
                "Remaining Connects, to decide whether a bid is affordable."),
    "list_messages": ({"account_id": S}, "marketplace", "Messages.",
                      "Client conversation threads and any new replies."),
    "market_stats": ({"skills": LIST}, "marketplace", "Stats.",
                     "Typical hourly price per skill from past jobs; use for pricing."),
    "search_evidence": ({"requirement": S}, "portfolio", "Search portfolio.",
                        "Find portfolio proof for one skill or requirement."),
    "get_item": ({"id": S}, "portfolio", "Get item.",
                 "Load one portfolio item when you already have its id."),
    "list_skills": ({}, "portfolio", "List skills.",
                    "Every skill the portfolio has evidence for."),
    "free_slots": ({"account_id": S}, "workspace", "Slots.",
                   "Free interview times on the calendar."),
}
# Overlapping extras that a "many fine-grained tools" design tends to grow.
EXTRA = [
    ("get_job_title", "marketplace", {"job_id": S}), ("get_job_budget", "marketplace",
                                                       {"job_id": S}),
    ("get_client_rating", "marketplace", {"client_id": S}),
    ("get_client_spend", "marketplace", {"client_id": S}),
    ("search_jobs_by_skill", "marketplace", {"skill": S}),
    ("search_case_studies", "portfolio", {"requirement": S}),
    ("search_reviews", "portfolio", {"requirement": S}),
    ("search_code", "portfolio", {"requirement": S}),
]


def toolsets():
    fine = [fn(k, v[2], v[0]) for k, v in OPS.items()]
    fine += [fn(n, n.replace("_", " ") + ".", p) for n, _, p in EXTRA]
    coarse = []
    for server in ("marketplace", "portfolio", "workspace"):
        ops = [k for k, v in OPS.items() if v[1] == server]
        props = {"operation": {"type": "string", "enum": ops}}
        for k in ops:
            props |= OPS[k][0]
        coarse.append(fn(server, f"All {server} actions.", props, ["operation"]))
    best = [fn(k, v[3], v[0]) for k, v in OPS.items()]
    return {"fine_grained": fine, "coarse": coarse, "rewritten": best}


def call(tools, instruction):
    body = {"model": MODEL, "temperature": 0, "max_tokens": 600, "reasoning_effort": "low",
            "tools": tools, "tool_choice": "auto",
            "messages": [{"role": "system", "content": "Call exactly one tool for the request."},
                         {"role": "user", "content": instruction}]}
    for _ in range(8):
        r = httpx.post(f"{P['base_url']}/chat/completions", json=body, timeout=60,
                       headers={"Authorization": f"Bearer {os.environ[P['api_key_env']]}"})
        if r.status_code == 429:
            wait = float(r.headers.get("retry-after", 10))
            if wait > 300:
                raise SystemExit(f"daily limit reached (retry after {wait}s)")
            time.sleep(wait + 1)
            continue
        if r.status_code == 400:  # the model produced an invalid tool call: counts as wrong
            return None, {}, 0
        r.raise_for_status()
        payload = r.json()
        calls = payload["choices"][0]["message"].get("tool_calls") or []
        tokens = payload["usage"]["total_tokens"]
        if not calls:
            return None, {}, tokens
        f = calls[0]["function"]
        try:
            return f["name"], json.loads(f["arguments"] or "{}"), tokens
        except json.JSONDecodeError:
            return f["name"], {}, tokens
    raise SystemExit("rate limited too long")


def main():
    cases, out = tasks()[:40], {}
    for name, tools in toolsets().items():
        tool_ok = arg_ok = total = 0
        wrong = []
        for instruction, op, expected in cases:
            picked, args, tokens = call(tools, instruction)
            total += tokens
            if name == "coarse":
                right = picked == OPS[op][1] and args.get("operation") == op
            else:
                right = picked == op
            good_args = right and all(v.lower() in json.dumps(args.get(k, "")).lower()
                                      for k, v in expected.items())
            tool_ok += right
            arg_ok += good_args
            if not good_args:
                wrong.append({"task": instruction, "picked": picked, "args": args})
        n = len(cases)
        out[name] = {"n": n, "model": MODEL, "tools": len(tools),
                     "tool_accuracy": round(tool_ok / n, 3),
                     "argument_accuracy": round(arg_ok / n, 3),
                     "tokens_per_task": round(total / n), "wrong": wrong}
        print(name, {k: v for k, v in out[name].items() if k != "wrong"}, flush=True)
        save("tool_granularity.json", out)


if __name__ == "__main__":
    main()
