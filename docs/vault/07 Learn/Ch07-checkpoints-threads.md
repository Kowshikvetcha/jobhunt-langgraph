---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/application]
source: docs/learn/07-checkpoints-threads.md
milestone: M3
aliases: ["Chapter 07", "07 — Checkpointers, threads, durability and time travel"]
---

# Ch07 — Checkpointers, threads, durability and time travel

> **An application must stop, be saved, and continue days later from another process: a checkpointer saves state after every super-step, one thread per attempt, `durability="sync"`, crash recovery with `ainvoke(None)`, and read-only time travel.**

## The problem
Discover and triage finish in a minute. An application needs *you*, maybe tomorrow; meanwhile the program exits and the laptop sleeps. The graph must resume exactly where it stopped, from a different process.

## Concepts taught
- [[Checkpointer]] — `AsyncSqliteSaver` on `state/checkpoints.db`; ~8 checkpoints per thread; `aget_state` returns a `StateSnapshot` (`values`, `next`, `interrupts`, `metadata`, ...). `InMemorySaver` for tests.
- [[Threads]] — `thread_id = job:<job id>:<attempt>`; one attempt = one thread; finished threads never run again; top-level, not subgraphs of a daily graph.
- [[Durability]] — `exit` / `async` (default) / `sync`. Applications use `sync`: a step that ran is a step that is saved.
- Crash recovery — `ainvoke(None, config)` re-runs only unfinished steps (`jobhunt continue`).
- Run `metadata` — `graph_version` stored on every checkpoint.
- [[Time travel]] — inspect (`aget_state_history`), replay (recorded answers replay too!), fork (`aupdate_state` writes a new branch).
- Pruning — `prune-threads` deletes old checkpoints; `applications` rows stay.

## In this repo
- [[apply-driver]] — `open_graph`, `thread_config`, `_run` (durability, lease, row sync), `continue_`, `history`, `prune`
- [[apply-graph]] — the graph, `GRAPH_VERSION`, the `tailor` + `answers` join
- [[core-applications]] — one row per thread, leases
- [[Checkpoints database]] · [[table-applications]]
- [[Spikes]] — `interrupt_resume.py` (cross-process resume, replay vs fork)
- [[Test suite#test_application.py]] · graph: [[Application (graph)]]

## Gotchas we hit
- **Replaying a checkpoint replays the human's answer** — resuming an old "waiting for approval" checkpoint with *reject* still produced *approve*. Fork first to answer differently.
- **Addressing one checkpoint needs `checkpoint_ns`** — writing a fork from `{thread_id, checkpoint_id}` fails with `KeyError('checkpoint_ns')`; use `""` or reuse `snapshot.config`.
- **A fork re-runs side effects** — a fork re-ran `record` and rewrote the domain row; hence history is read-only and side effects live in their own idempotent nodes.
- **A checkpointer only where the graph pauses** — discover and triage have none.

## Try it
- [[CLI reference#jobhunt apply]] — `--top 2`: two threads, each pauses
- [[CLI reference#jobhunt threads]] — their rows
- [[CLI reference#jobhunt history]] — checkpoints newest first; `--at <id>`
- [[CLI reference#jobhunt continue]] — crash recovery
- [[CLI reference#jobhunt prune-threads]]
- Experiments: switch `durability="sync"` to `"exit"` and run the crash test; print `.next` of a waiting thread.

## ADRs
- [[ADR-009-sqlite]] · [[ADR-018-thread-per-attempt]] · [[ADR-019-applications-table-leases]]

## Next chapter
→ [[Ch08-interrupts]]

## Related
- [[Learn MOC]]
- [[Application (graph)]]
- [[lib-langgraph-checkpoint-sqlite]]
- [[Runbook - troubleshooting]]
