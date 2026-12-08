# GigBid: a multi-agent freelancer copilot

GigBid finds freelance jobs, checks whether they are worth bidding on, drafts proposals where
claims link to portfolio evidence, and drafts client replies. Nothing is sent until a person
approves it.

![30-second demo](docs/images/demo.gif)

**Live link:** to be added. It is a tunnel to my laptop, not a cloud host, so it works only while
the laptop is on. **Demo video:** not recorded yet. **Public traces:** not published yet. **Report:** [docs/GigBid_RnD_Report.pdf](docs/GigBid_RnD_Report.pdf).

> The instructor's GigSim, persona data and dev set were not available to me. `gigsim/` and the
> corpora here are my own synthetic stand-in, so the numbers below are not comparable with the
> official simulator. See [docs/DATA_CARD.md](docs/DATA_CARD.md).

## Run it

```bash
docker compose -f infra/docker-compose.yml up --build   # http://localhost:8000
```

Or without Docker (Python 3.11+, Node 22):

```bash
pip install -e ".[dev]" && npm --prefix apps/web ci && make dev
```

Copy `.env.example` to `.env` and add `GROQ_API_KEY` for model-written drafts. Without a key the
app still works with a grounded template writer. Local sign-in: `reviewer@gigbid.local` /
`review-gigbid-2026` (change both for any public deployment).

## Architecture

```mermaid
flowchart LR
  UI[React] --> API[FastAPI] --> G[LangGraph graphs]
  G -->|MCP| P[Portfolio] & K[Marketplace] & S[Workspace]
  K --> PORT{One port} --> SIM[GigSim] & UP[Upwork MCP]
  G --> DB[(Postgres: checkpoints and memory)]
```

Analyst, Risk Assessor and Fit Matcher run in parallel; then decision, pricing, writer, claim
verification, Critic (at most two revisions), Compliance Guard and an approval interrupt.
Details: [architecture](docs/ARCHITECTURE.md), [graphs](docs/GRAPHS.md), [tools](docs/TOOLS.md).

## Retrieval results (120 dev jobs, `evals/results/rag_eval.json`)

| Variant | Recall@5 | nDCG@10 | p95 (s) |
|---|---|---|---|
| V0 naive | 0.787 | 0.773 | 0.04 |
| V2 hybrid | 0.905 | 0.858 | 0.007 |
| V3 rerank | 0.937 | 0.894 | 3.37 |
| **V9 skill graph (shipped)** | **0.940** | **0.933** | 0.01 |

With the model writer on 15 jobs, V0 to V9: unsupported claims per proposal 2.07 to 0.80, judge
score 2.53 to 3.73, simulated reply rate 0.27 to 0.60. The judge is not yet calibrated.

## Single agent, supervisor, graph (12 jobs, `architecture_comparison.json`)

| System | Completed | Bid accuracy | Unsupported per proposal | Tokens per job |
|---|---|---|---|---|
| **Hand-built graph** | 12/12 | 0.917 | 0.00 | 1,080 |
| Single ReAct agent | 12/12 | 0.833 | 1.17 | 2,156 |
| Prebuilt supervisor | 5/12 | 1.00 (subset) | 1.00 | 4,770 |

## The most surprising result

The scam and injection rules were perfect on the dev set and caught **0 of 20** attacks worded
differently. Rules plus a small model caught 18, with 2 false alarms in 10 harmless lines.

## Reproduce

`make test`, `make eval`, `python -m evals.runners.llm_eval` (needs a key),
`python -m evals.runners.tool_eval`, `python -m evals.runners.arch_eval`.

## Not done or not tested

Cloud deployment (the public link is a tunnel to my laptop), demo video, published write-up, LangSmith public traces, judge calibration
(sheet ready in `evals/results/judge_labels.csv`), human panel, live Upwork mode (written,
untested), GitHub MCP ingestion (written, untested), variants V6 and V7, the 2 November policy
update (not received), a local-model profile.

## Portfolio MCP server

Installable on its own: see [mcp_servers/portfolio/README.md](mcp_servers/portfolio/README.md).
