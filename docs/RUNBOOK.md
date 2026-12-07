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

## Deploy (one container)

The root `Dockerfile` serves the web app and API on port 7860 with GigSim and the MCP servers in
the same container. It fits a Hugging Face Docker Space or any container host. Set these as
secrets: `APP_SECRET_KEY`, `GROQ_API_KEY`, `REVIEWER_EMAIL`, `REVIEWER_PASSWORD`. SQLite state is
lost when a free host restarts; set `DATABASE_URL` to a hosted Postgres to keep it.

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
