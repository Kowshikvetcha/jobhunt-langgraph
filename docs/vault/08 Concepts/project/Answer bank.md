---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/memory]
source: src/jobhunt/answers/bank.py, src/jobhunt/answers/nodes.py
milestone: M4
aliases: [bank, saved answers, bank_key, compatible, lookup]
---
# Answer bank

> **In one sentence:** your past screening answers, kept in LangGraph's [[Store]] and searchable by meaning, reused for a new form only when the question is the same or safely similar.

## Why it matters here
The same questions come back in different words from every company. The first time only you can answer some of them; after that the pipeline remembers ([[ADR-021-answer-bank-store]]).

## How jobhunt uses it
- [[answers-bank]]: `namespace(model)` = `("answers", <sanitised embedding model>)`; `bank_key(question)` = hash of the normalised question; `lookup`, `save`, `all_items`.
- Reuse rules in `lookup`: exact key, or score ≥ `bank_min_score` (0.85) **and** `compatible()` (same numbers, countries, negation). Sensitive questions (legal, salary, self-identification) need an exact key.
- Position in `resolve_question` ([[answers-nodes]]): rules over the [[Facts file]] → **bank** → LLM proposal + judge → ask you. Facts first, so editing one fact updates every form.
- Written only in `save`, after the [[Batched interrupt]]; CLI `answers list/add/delete/import/reindex` ([[CLI reference#jobhunt answers list]]).

## The shape
```python
hit = await bank.lookup(store, bank_namespace(services), q["label"],
                        min_score=settings.answers.bank_min_score, exact_only=sensitive)
```

## Gotchas
- A miss costs one question asked of you; a wrong reuse could submit a false answer — the threshold leans toward asking.
- Saving twice overwrites the same key, so `save` is safe to repeat.

## Learn more
[[Ch09-store-memory]] · [[ADR-021-answer-bank-store]] · [[Test suite#test_answers_bank.py]]

## Related
[[Store]] · [[Embedding index]] · [[Facts file]] · [[Store database]] · [[Answers (subgraph)]]
