---
type: library
tags: [jobhunt/library, jobhunt/langgraph, jobhunt/storage]
source: pyproject.toml, uv.lock, src/jobhunt/apply/driver.py
milestone: M3
aliases: [langgraph-checkpoint-sqlite, AsyncSqliteSaver, AsyncSqliteStore]
---

# lib-langgraph-checkpoint-sqlite

> **LangGraph's SQLite persistence: `AsyncSqliteSaver` keeps paused application threads in `state/checkpoints.db`; `AsyncSqliteStore` keeps the answer bank, with vector search, in `state/store.db`.**

## Version
- `langgraph-checkpoint-sqlite>=3.1` (runtime); locked **3.1.3**.
- Brings `aiosqlite` (0.22.1, async access) and `sqlite-vec` (0.1.9, the vector-search extension). Declared at M0; the saver arrived in M3, the Store in M4.

## Why it was chosen
- [[ADR-009-sqlite]]: SQLite for all local state, in separate files. Postgres was rejected partly because async psycopg can't run on the Windows Proactor loop that Playwright needs.
- [[ADR-018-thread-per-attempt]]: one thread per attempt, saved with `durability="sync"`.
- [[ADR-021-answer-bank-store]]: the Store with an embedding index rather than a separate vector database.

## Where it is used
- [[apply-driver]]: `open_graph()` uses `AsyncSqliteSaver.from_conn_string(checkpoints_db)` and `open_store()` uses `AsyncSqliteStore.from_conn_string(store_db, index={"dims", "embed", "text_fields": ["question"]})` then `await store.setup()`. It compiles with `compile(checkpointer=saver, store=store)`.
- [[answers-bank]]: `store.aget`, `store.asearch(ns, query=..., limit=3)` and `store.aput(..., index=["question"])`. Nodes reach the store through `runtime.store`.
- Only the application graph has a checkpointer. Discover, triage and the tracker restart cheaply without one.
- Tests and spikes: [[Test suite#test_answers_bank.py]], [[Test suite#test_application.py]], and `interrupt_resume.py` / `store_subgraph.py` ([[Spikes]]).

## Gotchas
- The SQLite store reads `text_fields`, not the generic `fields`. With the wrong key it silently embeds the whole value, which cut a paraphrase's score from 0.913 to 0.488 ([[Ch09-store-memory]]).
- Namespace labels can't contain dots, so anything taken from config is sanitised.
- The async store batches writes in a background task that nothing awaits on close, which prints "Task was destroyed but it is pending!". `_stop_batch_task` cancels the task and awaits it.
- Writing a fork from one checkpoint needs `checkpoint_ns: ""` ([[Ch07-checkpoints-threads]]).
- Opening the store builds the embeddings client, so the API key is needed even for read-only commands.

## Related
- [[Checkpoints database]]
- [[Store database]]
- [[Checkpointer]]
- [[Store]]
- [[Embedding index]]
- [[lib-sqlite]]
- [[lib-langgraph]]
- [[Ch08-interrupts]]
