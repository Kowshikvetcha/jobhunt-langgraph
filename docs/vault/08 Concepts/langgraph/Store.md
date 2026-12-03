---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/memory]
source: src/jobhunt/apply/driver.py, src/jobhunt/answers/bank.py, src/jobhunt/answers/nodes.py
milestone: M4
aliases: [AsyncSqliteStore, long-term memory, runtime.store, namespace, aput, aget]
---
# Store

> **In one sentence:** the Store is LangGraph's long-term memory shared by every thread: JSON documents under a namespace tuple and a key, given to `compile(store=...)` and read in nodes as `runtime.store`.

## Why it matters here
Checkpoints belong to one application; your answer to "notice period?" for one company must be there for the next. That is the [[Answer bank]].

## How jobhunt uses it
- `apply.driver.open_store` opens `AsyncSqliteStore` on `state/store.db` with an [[Embedding index]] ([[apply-driver]], [[Store database]]).
- `open_graph` compiles the application graph with `store=`; subgraph nodes see it too.
- [[answers-bank]]: `lookup` (`aget` exact key, then `asearch`), `save` (`aput`), `all_items`; called from `rules_then_bank` / `save` in [[answers-nodes]], and from the Naukri drawer answerer in [[apply-submit]].
- CLI `answers list / add / delete / import / reindex` ([[CLI reference#jobhunt answers list]]).

## The shape
```python
ns = ("answers", "openai_text-embedding-3-small")
await store.aput(ns, bank_key(q), {"question": q, "answer": a, "source": "you"},
                 index=["question"])
item = await store.aget(ns, bank_key(q))           # exact, or None
hits = await store.asearch(ns, query=q, limit=3)    # by meaning, with .score
```

## Gotchas
- Namespace labels may not contain `.`: model names are sanitised (`namespace()`).
- Opening the store builds the embeddings client, so even read-only commands need the API key.
- The async store batches in a background task nothing awaits on close ("Task was destroyed but it is pending!"); `_stop_batch_task` cancels it.

## Learn more
[[Ch09-store-memory]] · [[ADR-021-answer-bank-store]] · [[Test suite#test_answers_bank.py]]

## Related
[[Embedding index]] · [[Answer bank]] · [[Checkpointer]] · [[Subgraphs]] · [[lib-langgraph-checkpoint-sqlite]]
