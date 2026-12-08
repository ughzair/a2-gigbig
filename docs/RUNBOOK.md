# Runbook

## Run locally

```bash
python -m venv .venv && . .venv/Scripts/activate   # Linux and macOS: .venv/bin/activate
pip install -e ".[dev]"
npm --prefix apps/web ci && npm --prefix apps/web run build
python scripts/run_local.py        # http://localhost:8000
```

The reviewer account is `REVIEWER_EMAIL` and `REVIEWER_PASSWORD`. Without them,
`run_local.py` uses a local-only default printed in the script.

## Full stack

```bash
docker compose -f infra/docker-compose.yml up --build
```

## Public link (tunnel from a laptop)

The app is not on a cloud host. An ngrok tunnel gives the local app a public address.

1. In `.env`, set `APP_SECRET_KEY` (long random text), `REVIEWER_EMAIL` and `REVIEWER_PASSWORD`.
   Do not use the local defaults, because they are public in this repository.
2. Delete `logs/` once, so that no account with a default password remains.
3. Start the app: `python scripts/run_local.py`.
4. In a second terminal: `ngrok http 8000`.

Keep the laptop plugged in, awake and online. Only port 8000 is exposed; GigSim on port 8081 stays
local. ngrok's free plan shows a warning page on the first visit (press **Visit Site**) and has
monthly traffic limits.

## Deploy to a container host (not done)

The root `Dockerfile` serves the web app and API on port 7860. It used about 660 MB at peak in a
local test, so a host should have at least 1 GB of memory.

## Schedules

GigSim is scanned every 15 minutes. Live Upwork mode uses 240 minutes: job posts do not need
minute-level reaction here, six reads a day per search is far from scraping behavior, and every
send still waits for a person. Proposals use `user:job` as the idempotency key.

## When something fails

| Symptom | What happens | What to do |
|---|---|---|
| Marketplace down | Red banner; scans return 503; jobs stay `queued` | Bring it back; `/api/sync` or the worker resumes |
| Down during submit | Job is `submit_queued` | Resumes from the checkpoint, submits once |
| Model rate limit | Backoff, then fallback model, then grounded template writer | Nothing |
| Budget exceeded | Thread shows `needs_attention` | Inspect the agent run |
| Node keeps failing | `dead_letter` with the error | Fix, then scan again |

## Tracing

Each run has a trace id that appears in the events table and the marketplace audit log. For
shareable traces set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY`; LangGraph sends node
traces automatically. Tool arguments are masked for email, phone, card and key patterns before
they are stored locally. LangSmith receives graph state directly, so use it only with synthetic
data.

## Replay a job

`graph.aget_state_history({"configurable": {"thread_id": "<user>:<job>"}})` lists checkpoints;
invoking with one checkpoint's config and `None` as input re-runs from that node.

## Policy changes

Edit `data/policy_pack/rules.yaml` (Connects surcharge, length limits, blocked patterns). It is
read on every call. `tests/unit/test_rules.py::test_policy_change_needs_no_code` checks this.
