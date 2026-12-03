---
type: moc
tags: [jobhunt/moc, jobhunt/graph]
source: langgraph.json, docs/graphs/
aliases: [Graphs, All graphs]
---

# Graphs MOC

> **Every LangGraph graph in jobhunt, plus the two plain-Python callers that serve them. The graphs never call each other: they share the database.**

## All graphs

| Note | Kind | Entry point | Thread | Run by | Milestone |
|---|---|---|---|---|---|
| [[JD summary (graph)]] | learning graph | `playground/jd_summary.py:graph` | none | `jobhunt hello`, Studio | M0 |
| [[Loop probe (graph)]] | diagnostic | `playground/loop_probe.py:graph` | none | Studio | M0 |
| [[Discover (graph)]] | top-level | `discover/graph.py` | none | `jobhunt discover`, daily run | M1, M7 |
| [[Triage (graph)]] | top-level | `triage/graph.py` | none | `jobhunt triage`, daily run | M2 |
| [[Application (graph)]] | top-level, checkpointed | `apply/graph.py` | `job:<id>:<n>` | `apply`/`approve`/…, daily run, console | M3–M7 |
| [[Answers (subgraph)]] | subgraph added as node | `answers/graph.py` | parent's | inside application | M4 |
| [[Tailor (subgraph)]] | subgraph called from node | `tailor/graph.py` | parent's / none | inside application, `jobhunt tailor` | M5 |
| [[Form agent]] | `create_agent` inside a node | `apply/form_agent.py` | none (`checkpointer=False`) | `read_form` | M6c |
| [[Tracker (graph)]] | top-level | `tracker/graph.py` | none | `jobhunt track`, daily run, console SSE | M8 |
| [[Daily run]] | plain Python caller | `runner.py` | — | `jobhunt run`, Windows task | M9 |
| [[Web console]] | FastAPI caller | `web/app.py` | — | `jobhunt console` | M9 |

`langgraph.json` serves eight graphs to Studio: jd_summary, discover, triage, application, answers, tailor, tracker, loop_probe ([[config-langgraph-json]]). `jobhunt diagrams` writes Mermaid for seven of them (plus `application_xray`) to `docs/graphs/`.

## How they share the database

```mermaid
flowchart LR
    D[Discover] -- "jobs, job_texts, boards,<br/>source_runs, discover_runs" --> DB[(Domain database)]
    DB -- "jobs to triage" --> T[Triage]
    T -- "triage, triage_runs" --> DB
    DB -- "qualified jobs" --> A[Application threads]
    A -- "applications, attempts, otp_codes" --> DB
    A <--> CK[(Checkpoints database)]
    A <--> ST[(Store database)]
    DB -- "applications (companies, sent jobs)" --> TR[Tracker]
    TR -- "mail, mail_runs, job_progress" --> DB
```

- No graph invokes another top-level graph; the handoff is a table. That keeps each one replaceable and runnable alone from the CLI.
- Subgraphs are different: [[Answers (subgraph)]] is a node of the application graph; [[Tailor (subgraph)]] is invoked from a node. Both save into the parent's thread.
- Per-job application threads must be top-level: an interrupt inside a subgraph pauses the whole parent, which is why the [[Daily run]] is not one big graph ([[ADR-039-daily-runner]]).

## Common conventions

- `state.py` / `nodes.py` / `graph.py` per package; `build()` returns the uncompiled builder, `graph = build().compile(name=...)` is exported for Studio.
- `context_schema=AppContext` everywhere ([[Runtime context]]).
- Large data (JDs, mail bodies, page text) never in state ([[ADR-011-postings-out-of-state]]).
- Fan-outs use `Send`, a reducer, and a node error handler that returns a record and `goto`s the barrier ([[Errors as data]]).

## Related

- [[System architecture]]
- [[Code walkthrough summary]]
- [[Domain database]]
- [[StateGraph]]
- [[Subgraphs]]
- [[Agent Server and Studio]]
- [[Ch01-langgraph-mental-model]]
