---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/memory]
source: src/jobhunt/apply/driver.py, src/jobhunt/answers/bank.py, config/models.toml
milestone: M4
aliases: [semantic search, asearch, text_fields, sqlite-vec, similarity score]
---
# Embedding index

> **In one sentence:** a Store index config (`dims`, `embed`, fields to embed) makes `aput` store a vector and `asearch(ns, query=...)` return items ranked by similarity score.

## Why it matters here
Screening questions come back reworded; search by meaning finds your earlier answer. But a high score is a hint, not proof: "authorized in country A?" and "... in country B?" score close and must never share an answer.

## How jobhunt uses it
- `open_store` in [[apply-driver]]: `{"dims": config("embeddings").dims, "embed": embeddings, "text_fields": ["question"]}`; the `embeddings` role is `text-embedding-3-small`, 1536 dims ([[config-models]]).
- `bank.save` also passes `index=["question"]`; `bank.lookup` searches top 3 ([[answers-bank]]).
- A hit is reused only if score ≥ `answers.bank_min_score` (0.85) **and** `compatible()` (same numbers, countries, negation); sensitive questions need an exact key.
- The namespace includes the model name; `jobhunt answers reindex` copies answers to a new model's namespace.
- Tests use `BagOfWordsEmbeddings` (no network) ([[Test fakes and fixtures]]).

## The shape
```python
index = {"dims": 1536, "embed": embeddings, "text_fields": ["question"]}
async with AsyncSqliteStore.from_conn_string(str(store_db), index=index) as store:
    for hit in await store.asearch(ns, query=question, limit=3):
        if hit.score >= min_score and compatible(question, hit.value["question"]): ...
```

## Gotchas
- The SQLite store reads `text_fields`; the generic `IndexConfig` says `fields`, which is **silently ignored** — the whole JSON was embedded and a reworded question scored 0.488 instead of 0.913 (`test_only_the_question_is_embedded`).
- Embedding calls are not counted in the [[LLM budget]].

## Learn more
[[Ch09-store-memory]] · [[ADR-021-answer-bank-store]]

## Related
[[Store]] · [[Answer bank]] · [[Model roles]] · [[lib-sqlite]] · [[Store database]]
