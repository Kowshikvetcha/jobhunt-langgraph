# ADR-018: One top-level LangGraph thread per application attempt, saved synchronously

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M3

## Context
An application pauses for a human, possibly for days, and is resumed from
another process. Several applications are open at once. A failed attempt may be
retried later, and an attempt's history must stay explainable.

## Options considered
1. **One big daily-run graph** with each job as a subgraph. An interrupt inside a subgraph pauses the whole parent thread: one job waiting for you would block all others.
2. **One thread per job** (`job:<id>`), reused across attempts. Retrying would continue or rewrite the history of the failed attempt.
3. **One top-level thread per attempt** (`job:<id>:<n>`), started by plain Python (the driver; later the daily runner).

## Decision
Option 3.
- Checkpointer: `AsyncSqliteSaver` on `state/checkpoints.db`.
- Every run uses `durability="sync"`: a checkpoint is on disk before the next step starts.
- A finished thread is never invoked again; a new attempt gets attempt `n+1` and a new thread.
- `graph_version` goes into the run metadata (stored on every checkpoint) and onto the applications row.
- History is read-only from the CLI; checkpoints of attempts that ended are pruned after N days (`prune-threads`), the domain rows stay.

## Consequences
- Crash recovery is `ainvoke(None, config)` (`jobhunt continue`); finished steps do not re-run.
- `sync` costs a little latency per step — irrelevant next to a human pause.
- Discover and triage stay checkpoint-free: they restart cheaply and triage's LLM answers are cached (ADR-015).

## Links
- https://docs.langchain.com/oss/python/langgraph/persistence
- https://docs.langchain.com/oss/python/langgraph/durable-execution
- `src/jobhunt/apply/driver.py`, `scripts/spikes/interrupt_resume.py`
