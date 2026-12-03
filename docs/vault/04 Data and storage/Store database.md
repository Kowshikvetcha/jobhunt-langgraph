---
type: storage
tags: [jobhunt/storage, jobhunt/langgraph]
source: src/jobhunt/apply/driver.py
milestone: M4
aliases: [store.db, state/store.db, AsyncSqliteStore]
---

# Store database

> **`state/store.db` — LangGraph's long-term Store holding the answer bank: your earlier screening answers, searchable by meaning.**

## Owner

- Library: [[lib-langgraph-checkpoint-sqlite]] — `langgraph.store.sqlite.aio.AsyncSqliteStore`; vector search runs inside SQLite through sqlite-vec.
- The schema is created by the library (`await store.setup()`): items plus their vectors.
- Path: `Paths.store_db` ([[core-settings]]).

## Where it is opened

- `open_store(services)` in [[apply-driver]], with an index config:
  - `dims` = `[embeddings] dims` from [[config-models]] (1536 by default)
  - `embed` = the `embeddings` role model ([[core-models]], [[lib-openai-models]])
  - `text_fields = ["question"]` — embed the question only
- `open_graph` opens it next to the checkpointer → `compile(store=...)`, so every node and subgraph sees it as `runtime.store` ([[Store]]).
- The `jobhunt answers ...` commands in [[cli]] and the console ([[web-app]]) open it too.

## What is inside

| Part | Value |
|---|---|
| Namespace | `("answers", <sanitised embedding model name>)` — vectors of different models are not comparable |
| Key | hash of the normalised question (saving twice overwrites, never duplicates) |
| Value | `{question, answer, source, saved_at}` |
| Index | embedding of `question` |

Read and written by [[answers-bank]] (`aget`, `asearch`, `aput(..., index=["question"])`), called from [[answers-nodes]].
A similar question is reused only at or above `[answers] bank_min_score` **and** when both questions name the same numbers and countries ([[Answer bank]], [[ADR-021-answer-bank-store]]).

## Gotchas

- The SQLite store reads `text_fields`; the generic `IndexConfig` key `fields` is **silently ignored**, and then the whole JSON value (answer and date included) is embedded, diluting matches ([[Ch09-store-memory]]).
- Async stores batch in a background task nobody awaits on close → "Task was destroyed but it is pending!"; `_stop_batch_task` cancels it explicitly.
- A new embeddings model starts an empty namespace; `jobhunt answers reindex` copies the answers over ([[CLI reference#jobhunt answers reindex]]).

## Related

- [[Store]]
- [[Embedding index]]
- [[Answer bank]]
- [[answers-bank]]
- [[apply-driver]]
- [[Checkpoints database]]
- [[ADR-021-answer-bank-store]]
- [[Storage MOC]]
