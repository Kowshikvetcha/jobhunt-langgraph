---
type: storage
tags: [jobhunt/storage, jobhunt/langgraph]
source: src/jobhunt/apply/driver.py
milestone: M3
aliases: [checkpoints.db, state/checkpoints.db, AsyncSqliteSaver]
---

# Checkpoints database

> **`state/checkpoints.db` — LangGraph's execution state for every application thread: where it paused, what each node wrote, every earlier step.**

## Owner

- Library: [[lib-langgraph-checkpoint-sqlite]] — `langgraph.checkpoint.sqlite.aio.AsyncSqliteSaver`.
- The schema is created and owned by the library; jobhunt never queries it with SQL, only through the graph API.
- Path: `Paths.checkpoints_db` ([[core-settings]]).

## Where it is opened

- `open_graph(services)` in [[apply-driver]]: `AsyncSqliteSaver.from_conn_string(state/checkpoints.db)` together with the [[Store database]], then `build().compile(checkpointer=saver, store=store, name="application")`.
- Callers of `open_graph`: [[cli]] (`apply`, `approve`, `continue`, `history`, `prune-threads`, ...), [[runner]] (the daily run), [[web-app]] (console pages).
- LangGraph Studio / `langgraph dev` supplies its **own** checkpointer instead ([[config-langgraph-json]], [[Agent Server and Studio]]).

## What is inside

- One **thread** per application attempt, id `job:<job id>:<attempt>` ([[Threads]], [[ADR-018-thread-per-attempt]]).
- A checkpoint after every super-step, invoked with `durability="sync"` — on disk before the next step starts ([[Durability]]).
- Pending interrupts (review, approve, answer questions, hand-off) that `Command(resume=...)` continues ([[Interrupts]], [[Command resume]]).
- Run metadata: `graph_version` and `application_id` are stored on every checkpoint (`thread_config` puts them in the run config's `metadata`).
- Subgraph state ([[Answers (subgraph)]], [[Tailor (subgraph)]]) under their own `checkpoint_ns`.

## How the code uses it

| Need | API (in [[apply-driver]]) |
|---|---|
| Where is the thread? | `graph.aget_state(config)` → copied into [[table-applications]], so `jobhunt pending` never opens a thread |
| History / time travel | `graph.aget_state_history(config)`, `state_at(checkpoint_id)` ([[Time travel]]) |
| Prune | `graph.checkpointer.adelete_thread(thread_id)` for attempts that ended more than N days ago (`prune`) |

## Gotchas

- Addressing one checkpoint for a *write* (a fork) also needs `checkpoint_ns=""`, or `aupdate_state` raises `KeyError('checkpoint_ns')` (comment in `thread_config`).
- Every CLI command is its own process: between `apply` and `approve` nothing is in memory — this file is the only link ([[Ch08-interrupts]]).
- Disposable only for **finished** threads; the domain record of an attempt stays in [[Domain database]].

## Related

- [[Checkpointer]]
- [[Ch07-checkpoints-threads]]
- [[apply-driver]]
- [[Application (graph)]]
- [[Store database]]
- [[Domain database]]
- [[Storage MOC]]
- [[CLI reference#jobhunt prune-threads]]
