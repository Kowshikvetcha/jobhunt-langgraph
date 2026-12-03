---
type: module
tags: [jobhunt/module, jobhunt/apply]
source: src/jobhunt/apply/driver.py
milestone: M3
aliases: [apply/driver.py, jobhunt.apply.driver, open_graph, open_store, decide, continue_]
---

# apply-driver

> **Plain Python that runs application threads: start, resume with your decision, continue after a crash, inspect history, prune — with a lease around every run.**

## Purpose

Every CLI command is a separate process. What connects them is the checkpointer (`state/checkpoints.db`): `apply` runs a thread until it pauses and exits; a later `approve` opens the same thread by id and resumes it with `Command(resume=...)`. In between nothing is in memory. The driver also mirrors each thread's position into [[table-applications]], so "what is waiting for me?" is one SQL query.

## Where it sits

- Called by [[cli]] (`apply`, `approve`, `reject`, `answer`, `sent`, `done`, `continue`, `history`, `prune-threads`, `answers …`), the [[runner]] and the console [[web-app]].
- Compiles [[apply-graph]] with `AsyncSqliteSaver` ([[Checkpoints database]]) and `AsyncSqliteStore` ([[Store database]]).
- Uses [[core-applications]] (`create`, leases, `update`, `finished_before`), [[core-context]] (`AppContext`), [[core-models]] (embeddings for the store index), [[core-settings]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `NotWaiting` | exception | the attempt is not paused for this kind of answer |
| `Finished` | exception | the attempt has ended; a new attempt gets a new thread |
| `open_store(services)` | async ctx manager | the answer bank: `AsyncSqliteStore` on `state/store.db` with a vector index (`dims`, `embed`, `text_fields=["question"]`) |
| `_stop_batch_task` | helper | cancels the store's background batching task before it is dropped |
| `open_graph(services)` | async ctx manager | `build().compile(checkpointer=saver, store=store, name="application")` |
| `thread_config(app, checkpoint_id=None)` | function | `{"configurable": {"thread_id", ...}, "metadata": {"graph_version", "application_id"}}`; adds `checkpoint_ns=""` when addressing one checkpoint |
| `_sync_row` | helper | after a run: interrupts → stage `waiting` + `waiting_kind`; `next` → `running`; ended → clear `last_error` |
| `_run` | helper | take lease → `ainvoke(..., context=AppContext(...), durability="sync")` → on error store `last_error` (not for `ValidationError`) → `_sync_row` → release lease |
| `start` | async | `open_attempt` + `run_attempt` |
| `open_attempt` | async | creates the applications row (attempt `n`, thread `job:<id>:<n>`; raises if one is open) |
| `run_attempt` | async | runs a new thread with `{job_id, mode, application_id}` |
| `waiting_payload` | async | the pending interrupt's payload, read from the checkpoint |
| `decide` | async | resume a `review` / `approve` pause with `{decision, note, packet_hash}`; at a `questions` pause only reject (→ `abandon`); refuses `check_sent` / `handoff` with the right command |
| `answer_sent` | async | resume `check_sent` with `{sent, note}` |
| `answer_handoff` | async | resume `handoff` with `{done, note}` |
| `answer_questions` | async | resume the answers subgraph's pause with `{answers: {...}}` (sent to the **parent** thread) |
| `continue_` | async | `ainvoke(None)`: carry on from the last checkpoint; refuses a thread that is waiting |
| `LiveNeedsYou` | exception | a queued approval of a live thread is refused |
| `apply_request` | async | apply one queued console decision (`decide` / `answer` / `handoff` / `sent`); never with submit permission |
| `history` | async | `aget_state_history` rows: checkpoint id, step, source, next, waiting kinds, created_at, graph_version |
| `state_at` | async | the state at one checkpoint (read-only time travel) |
| `prune` | async | `adelete_thread` for attempts that ended more than N days ago; rows stay |

## How it works

```mermaid
sequenceDiagram
    participant CLI as jobhunt approve 7
    participant D as driver._run
    participant A as applications row
    participant G as graph (checkpointer)
    CLI->>D: decide(app 7, approve, packet_hash)
    D->>A: take_lease (conditional UPDATE)
    D->>G: ainvoke(Command(resume=...), durability="sync")
    G-->>D: pauses again or ends
    D->>G: aget_state()
    D->>A: stage / waiting_kind / last_error
    D->>A: release_lease (finally)
```

`allow_submit` reaches the context only from `decide(..., allow_submit=True)` with decision `approve`, or `continue_(..., allow_submit=True)`.

## Design decisions

- [[ADR-018-thread-per-attempt]] — threads per attempt, `durability="sync"`, metadata, pruning.
- [[ADR-019-applications-table-leases]] — the mirror row and the lease.
- [[ADR-021-answer-bank-store]] — `open_store` and its index config.
- [[ADR-030-live-submit-protocol]] — `allow_submit` only from your command.
- [[ADR-040-web-console]] — queued decisions (`apply_request`).

## Concepts used

[[Checkpointer]] · [[Threads]] · [[Durability]] · [[Command resume]] · [[Interrupts]] · [[Time travel]] · [[Store]] · [[Embedding index]] · [[Leases]] · [[Runtime context]] · [[Permission in context]] · [[Resume requests queue]] · [[Dependency injection]]

## Libraries

[[lib-langgraph]] · [[lib-langgraph-checkpoint-sqlite]] · [[lib-sqlite]] · [[lib-python-stdlib]]

## Config and data

[[Checkpoints database]] · [[Store database]] · [[table-applications]] · [[table-resume_requests]]

## Tests

[[Test suite#test_application.py]] · [[Test suite#test_answers_flow.py]] · [[Test suite#test_submit_flow.py]] · [[Test suite#test_runner.py]] · [[Test suite#test_console.py]]

## Gotchas

- `# LEARN:` `index` tells the Store to embed the `question` field with the embeddings role; the SQLite store reads `text_fields` (the generic config says `fields`): a wrong key is ignored silently and the **whole value** is embedded.
- `# LEARN:` async stores batch in a background task that nothing awaits on close; `_stop_batch_task` avoids "Task was destroyed but it is pending!" (the console opens a store per page).
- `# LEARN:` `compile(store=...)` makes the store available to every node, subgraphs included, as `runtime.store`.
- `# LEARN:` `metadata` in the run config is stored on every checkpoint it writes.
- Addressing one checkpoint for writing needs `checkpoint_ns` (`""` = top-level graph); reading works without it.
- `# LEARN:` invoking with `None` means "no new input: carry on"; finished steps do not re-run. History is read-only: a replay would re-run nodes, and one of them submits.

## Related

[[pkg-apply]] · [[apply-graph]] · [[apply-state]] · [[core-applications]] · [[cli]] · [[runner]] · [[CLI reference#jobhunt approve]] · [[CLI reference#jobhunt continue]] · [[Ch07-checkpoints-threads]] · [[Ch08-interrupts]]
