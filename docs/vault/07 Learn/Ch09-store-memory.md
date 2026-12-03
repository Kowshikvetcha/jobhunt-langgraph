---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/answers]
source: docs/learn/09-store-memory.md
milestone: M4
aliases: ["Chapter 09", "09 — The Store"]
---

# Ch09 — The Store: long-term memory for your answers

> **Checkpoints belong to one thread; the Store is memory shared by every thread. The answer bank lives there, searched by meaning — but reused only when the match is near-identical *and* compatible.**

## The problem
Screening questions repeat across companies in different words. What you answered for one company's thread must be readable by another's. And some questions *look* alike but must never share an answer (work authorisation for two different countries).

| | Checkpointer | Store |
|---|---|---|
| Scope | one thread | every thread/graph given it |
| Holds | state after each super-step | your JSON documents |
| Addressed by | `thread_id` (+ `checkpoint_id`) | namespace tuple + key |
| Written | automatically | only on `aput` |
| Here | `state/checkpoints.db` | `state/store.db` (answer bank) |

## Concepts taught
- [[Store]] — `aput`, `aget`, `asearch`, `adelete`; namespace `("answers", <embedding model>)` (vectors from two models aren't comparable; `reindex` copies across). Labels may not contain `.`.
- Keys — hash of the normalised question: saving twice replaces, never duplicates.
- [[Embedding index]] — `dims`, `embed`, `text_fields=["question"]`; embed only what you search *by*.
- `runtime.store` — passed once to `compile(store=...)`, visible in every node including subgraphs; not checkpointed.
- A score is a hint — reuse needs exact key, or score ≥ 0.85 **and** `compatible()` (same numbers, countries, negation); sensitive questions exact only. Real scores: paraphrases 0.68–0.79, identical 0.95–1.00.
- [[Answer bank]] order — rules over facts → bank → LLM proposal checked by the judge → ask you / leave blank. Facts first so one edit updates every form.
- [[Facts file]] — `data/facts.toml`, never sent to an LLM.
- Writes after the pause, in `save` — safe to repeat.

## In this repo
- [[answers-bank]] — `namespace`, `bank_key`, `compatible`, `lookup`, `save`
- [[apply-driver]] — `open_store` (index config), `open_graph`
- [[answers-nodes]] — `resolve_question`, `save`
- [[answers-resolvers]] — `match_option`
- [[answers-facts]] — the `Facts` model
- [[cli]] — `answers list / add / delete / import / reindex`
- [[Store database]] · [[Spikes]] (`store_subgraph.py`)
- [[Test suite#test_answers_bank.py]] (tests use bag-of-words fake embeddings)

## Gotchas we hit
- **`fields` is silently ignored by the SQLite store** — it reads `text_fields`; with the wrong key it embedded the whole JSON value and a rewording scored 0.488 instead of 0.913. Fixed + `index=["question"]` on every `aput` + a test.
- **No dots in namespace labels.**
- **High similarity ≠ same question** — country, numbers and "not" barely move the vector.
- **Fitting answers to options** — ranges with glued units; on a shared boundary, years you *have* take the range that starts there, days you *wait* the range that ends there; other overlaps are asked.
- **Embedding calls are outside the LLM budget.**
- **Opening the store builds the embeddings client**, so read-only commands need the key.

## Try it
- [[CLI reference#jobhunt answers list]] (`--search`) · [[CLI reference#jobhunt answers add]] · [[CLI reference#jobhunt answers import]] · [[CLI reference#jobhunt answers delete]] · [[CLI reference#jobhunt answers reindex]]
- Experiments: search three wordings and pick a threshold; add a high-scoring but incompatible pair to the tests; switch `text_fields` back to `fields`.

## ADRs
- [[ADR-021-answer-bank-store]] · [[ADR-022-facts-and-sensitive-answers]]

## Next chapter
→ [[Ch10-subgraphs]]

## Related
- [[Learn MOC]]
- [[Answers (subgraph)]]
- [[data-facts]]
- [[lib-langgraph-checkpoint-sqlite]]
