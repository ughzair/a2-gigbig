# Architecture

```mermaid
flowchart LR
  UI[React web app] -->|REST + SSE| API[FastAPI]
  API --> G[LangGraph: bid and conversation graphs]
  W[Arq worker] --> G
  G --> C[(Checkpointer: Postgres or SQLite)]
  G --> M[(Memory store: style and outcomes)]
  G -->|MCP| P[Portfolio server]
  G -->|MCP| K[Marketplace server]
  G -->|MCP| S[Workspace server]
  K --> PORT{Marketplace port}
  PORT --> SIM[GigSim stand-in]
  PORT --> UP[Upwork official MCP]
  P --> R[(Qdrant + BM25 + skill graph)]
```

The generated graph diagrams are in [GRAPHS.md](GRAPHS.md).

## Why each agent exists

| Node | Why it is separate | Uses a model |
|---|---|---|
| Scout | Finds and de-duplicates jobs on a schedule, outside the per-job thread. | No |
| Job Analyst | Turns free text into a `JobSpec` that later steps can decide on. | No (rules) |
| Risk Assessor | Scam and injection checks must not share a prompt with writing. | Yes, plus rules |
| Fit Matcher | Maps each requirement to portfolio evidence. | No (retrieval) |
| Decision | Skip, watch or bid from thresholds in `agent/config.yaml`. | No |
| Pricing Strategist | Market rates, client budget, floor and Connects value. | No |
| Proposal Writer | The only step that writes persuasive text. | Yes |
| Claim Verifier | Removes unsupported claims before anyone reviews the draft. | No (rules + reranker) |
| Critic | Sends a weak draft back, at most twice. | Yes |
| Compliance Guard | Deterministic policy enforcement that a prompt cannot talk around. | No |
| Client Liaison | Classifies replies and drafts answers and interview slots. | Yes |

## State, trace and memory

State (`agent/state.py`) holds only what one job or conversation needs now. The execution trace
records each tool name, arguments, result and time, and is written to the `events` table with a
trace id. Long-term memory holds only promoted knowledge (`agent/memory/promotion_rules.py`): a
style rule needs the same kind of edit twice, and an outcome is stored only after a reply,
interview or hire.

## Safety boundary

A model never holds the right to send. `submit_proposal` and `send_message` need an HMAC token
that is created after the LangGraph `interrupt()` returns an approval, and the token is bound to
the exact payload.
