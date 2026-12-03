---
type: adr
tags: [jobhunt/adr, jobhunt/application]
source: docs/decisions/ADR-018-thread-per-attempt.md
milestone: M3
aliases: [ADR-018, "ADR 018", Thread per attempt decision]
---

# ADR-018: One top-level LangGraph thread per application attempt, saved synchronously

> **Each attempt is its own thread `job:<id>:<n>` on `AsyncSqliteSaver`, run with `durability="sync"`; a finished thread is never invoked again; history is read-only from the CLI.**

## Status
Accepted · **M3** · 2026-11-29

## Context
- An application pauses for a human, possibly for days, and is resumed from another process.
- Several applications are open at once; a failed attempt may be retried; an attempt's history must stay explainable.

## Decision
- **Option 3:** one top-level thread per attempt (`job:<id>:<n>`), started by plain Python (the driver; later the daily runner).
- Checkpointer: `AsyncSqliteSaver` on `state/checkpoints.db`.
- Every run uses `durability="sync"`: a checkpoint is on disk before the next step starts.
- A finished thread is never run again; a new attempt gets `n+1` and a new thread.
- `graph_version` goes into run metadata (stored on every checkpoint) and onto the applications row.
- History is read-only from the CLI; checkpoints of ended attempts are pruned after N days (`prune-threads`); domain rows stay.

## Alternatives considered
| Option | Verdict |
|---|---|
| One big daily-run graph, each job a subgraph | an interrupt in a subgraph pauses the whole parent: one waiting job blocks all |
| One thread per job (`job:<id>`) reused across attempts | a retry would continue or rewrite the failed attempt's history |
| **One top-level thread per attempt** (chosen) | independent pauses, intact history |

## Consequences / trade-offs
- Crash recovery is `ainvoke(None, config)` (`jobhunt continue`); finished steps do not re-run.
- `sync` adds a little latency per step — irrelevant next to a human pause.
- Discover and triage stay checkpoint-free: they restart cheaply and triage's LLM answers are cached.

## Where in the code
- [[apply-driver]] — `open_graph`, `thread_config`, `_run`, `continue_`, `history`, `prune`
- [[apply-graph]] — `GRAPH_VERSION` (now `application-v7`)
- [[Checkpoints database]]
- [[Test suite#test_application.py]]

## Concepts
- [[Checkpointer]] · [[Threads]] · [[Durability]]
- [[Time travel]] — why history stays read-only
- [[Interrupts]] — the pause that makes threads necessary
- [[Subgraphs]] — why not one graph of graphs

## Related ADRs
- [[ADR-019-applications-table-leases]] — the domain mirror of each thread
- [[ADR-020-approval-binding]] — what a resumed approval may do
- [[ADR-030-live-submit-protocol]] — why `sync` durability matters for submits
- [[ADR-039-daily-runner]] — the runner starts these threads

## Related
- [[Decisions MOC]]
- [[Ch07-checkpoints-threads]]
- [[Application (graph)]]
- [[CLI reference#jobhunt continue]]
- [[CLI reference#jobhunt prune-threads]]
