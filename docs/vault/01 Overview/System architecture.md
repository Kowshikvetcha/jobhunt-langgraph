---
type: overview
tags: [jobhunt/overview, jobhunt/architecture]
source: docs/architecture.md, README.md, langgraph.json
aliases: [Architecture, System overview, Layers]
---

# System architecture

> **Four independent LangGraph graphs share one SQLite domain database; plain-Python callers (CLI, daily run, web console, evaluations) decide when each graph runs.**

## System overview

```mermaid
flowchart TB
    subgraph callers["callers (plain Python)"]
        RUN["daily run<br/>runner.py · Windows task"]
        CLI["CLI<br/>cli.py"]
        WEB["web console<br/>web/app.py · 127.0.0.1"]
        EVAL["evaluations<br/>evals/ · LangSmith aevaluate"]
    end
    subgraph graphs["LangGraph graphs"]
        DISC["discover<br/>Send × ~115 sources + Naukri scan"]
        TRI["triage<br/>rules → LLM facts → verdict → judge"]
        APP["application (one thread per job)<br/>load → tailor ∥ read_form → answers<br/>→ fill_form → approve ⏸ → submit"]
        TRK["tracker<br/>Gmail → screen → sort (batches) → match"]
    end
    subgraph store["state/ (SQLite, gitignored)"]
        DOM[("jobhunt.db<br/>jobs, triage, applications,<br/>attempts, mail, progress")]
        CK[("checkpoints.db<br/>application threads")]
        ST[("store.db<br/>answer bank + vectors")]
        ART[/"artifacts/<br/>résumés, screenshots"/]
    end
    EXT["outside: ATS boards & forms, Naukri,<br/>Gmail (read-only), OpenAI"]
    RUN --> DISC & TRI & APP & TRK
    CLI --> DISC & TRI & APP & TRK
    WEB --> APP & TRK
    EVAL -. "same code paths,<br/>fictional cases" .-> TRI & APP & TRK
    DISC & TRI & APP & TRK --> DOM
    APP --> CK & ST & ART
    graphs <--> EXT
```

**Key rule:** the graphs never call each other. They share the [[Domain database]]. Each application is its own top-level thread in the [[Checkpoints database]], so a pause waits on disk for days; the callers decide when a graph runs, and only a call *you* make carries permission to submit ([[ADR-030-live-submit-protocol]], [[ADR-039-daily-runner]]).

## The graphs

| Graph | Thread | Purpose | Milestone |
|---|---|---|---|
| [[JD summary (graph)]] | none | learning graph: summarise a JD, judge loop | M0 |
| [[Discover (graph)]] | none (one-shot) | `Send` fan-out over boards and feeds, source health, board discovery; Naukri scan | M1, M7 |
| [[Triage (graph)]] | none (one-shot) | title gate → rule gates → LLM fit facts (cached) → code verdict → judge (cached) | M2 |
| [[Application (graph)]] | one per attempt, `job:<id>:<n>` | load → tailor ∥ (read_form → answers) → fill_form → prepare → approve ⏸ → submit → record | M3–M7 |
| [[Answers (subgraph)]] | parent's | facts → Store → LLM + judge → one pause → bank | M4 |
| [[Tailor (subgraph)]] | parent's (called from a node) | rewrite with citations → rules → judge → loop → revert → PDF | M5 |
| [[Form agent]] | stateless (`checkpointer=False`) | `create_agent` with read-only tools inside `read_form` | M6c |
| [[Tracker (graph)]] | none (one-shot) | Gmail → rules screen → batched LLM sort → code match → job progress | M8 |
| [[Loop probe (graph)]] | none | diagnostic: which event loop a node runs on | M0 |

Callers: [[Daily run]] (M9), [[Web console]] (M9), [[cli]], [[evals-harness]] (M10), LangGraph Studio via `langgraph.json` ([[Agent Server and Studio]]).

## Layers

| Layer | Where | Owns |
|---|---|---|
| Interfaces | [[cli]], [[web-app]], [[runner]], Studio | parse options, build the run's context, stream progress, print |
| Graphs | `*/graph.py`, `*/nodes.py`, `*/state.py` | the order of things: wiring, policies, state shapes |
| Domain code | `discover/sources/`, `triage/rules.py`, `answers/resolvers.py`… | what each step does — plain Python, no LangGraph |
| Core services | [[pkg-core]] | settings, env isolation, models, budget, HTTP, databases, browser, Gmail, privacy |
| Storage | `state/` | [[Domain database]], [[Checkpoints database]], [[Store database]], [[HTTP cache database]], [[LLM cache database]], [[Artifacts folder]] |

Rule of thumb from the walkthrough: **graph files decide the order of things; domain files decide what each thing does.** A gate or a fetcher can be unit-tested without any graph.

## How a node gets its dependencies

Nodes never import a model, a database or an HTTP client. They read the run's context: `AppContext(mode, allow_submit, services, http)` ([[core-context]]), declared as every graph's `context_schema`. `build_services()` ([[core-services]]) activates the project's own `.env`, loads settings, opens the databases, builds the model registry and the budget. Tests pass fakes through the same context; Studio passes none, so defaults are built. See [[Dependency injection]] and [[Runtime context]].

## Domain tables (state/jobhunt.db)

| Table | Holds | Since |
|---|---|---|
| [[table-llm_usage]] | every LLM call's tokens and cost | M0 |
| [[table-jobs]] / [[table-job_texts]] | postings / their descriptions (kept apart, ADR-011) | M1 |
| [[table-boards]], [[table-discover_runs]], [[table-source_runs]] | board registry, runs, per-source health | M1 |
| [[table-triage]], [[table-triage_runs]] | verdict per job, runs | M2 |
| [[table-applications]] | one row per attempt (= thread): stage, waiting kind, outcome, lease | M3 |
| [[table-attempts]], [[table-otp_codes]] | live submit tries (write-ahead), used security codes | M6b |
| [[table-mail]], [[table-mail_runs]], [[table-job_progress]] | tracker's record | M8 |
| [[table-resume_requests]] | console decisions queued while a thread was leased | M9 |

Schema changes are numbered migrations ([[Schema migrations]]).

## Related

- [[Graphs MOC]]
- [[Storage MOC]]
- [[Code MOC]]
- [[Repository layout]]
- [[Tech stack]]
- [[ADR-001-graph-api]]
- [[ADR-009-sqlite]]
- [[Code walkthrough summary]]
