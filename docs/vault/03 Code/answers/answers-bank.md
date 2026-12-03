---
type: module
tags: [jobhunt/module, jobhunt/answers, jobhunt/store]
source: src/jobhunt/answers/bank.py
milestone: M4
aliases: [answers/bank.py, jobhunt.answers.bank, answer bank, compatible, bank_key]
---

# answers-bank

> **Your past answers in LangGraph's Store, found again by meaning — but only when the questions are truly compatible.**

## Purpose

A Store is LangGraph's long-term memory: checkpoints belong to one thread, the Store is shared by every thread, so the answer you gave for one job is there for the next. Items live under a namespace and a key; with an embedding index, `asearch(namespace, query=...)` finds items by meaning with a similarity score.

## Where it sits

Used by `rules_then_bank` and `save` in [[answers-nodes]] (step 2 of the funnel, after rules, before the LLM), and by the `jobhunt answers …` commands in [[cli]]. The store itself is opened by `open_store` in [[apply-driver]] ([[Store database]]). Uses `norm_label` from [[answers-resolvers]] and `COUNTRY_NAMES` from [[triage-rules]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `namespace(embedding_model)` | function | `("answers", <model name sanitised>)`: vectors from different models are not comparable |
| `bank_key(question)` | function | sha256 of the normalised question, 16 hex: the same question always lands on the same item |
| `compatible(a, b)` | function | same numbers, same countries (incl. US/USA/UK/UAE/EU), same negation — whatever the score |
| `BankHit` | dataclass | `key`, `question`, `answer`, `score`, `exact` |
| `lookup(store, ns, question, min_score, exact_only)` | async | exact key first; else (unless `exact_only`) the first of 3 search hits with score ≥ `min_score` that is `compatible` |
| `save(store, ns, question, answer, source)` | async | `aput` `{question, answer, source, saved_at}` with `index=["question"]`; saving twice overwrites |
| `all_items(store, ns, query, limit)` | async | listing / search for the CLI |

## Design decisions

[[ADR-021-answer-bank-store]] · [[ADR-022-facts-and-sensitive-answers]]

## Concepts used

[[Store]] · [[Embedding index]] · [[Answer bank]] · [[Rules-first funnel]] · [[Fail closed]]

## Libraries

[[lib-langgraph]] · [[lib-langgraph-checkpoint-sqlite]] · [[lib-openai-models]]

## Config and data

[[config-settings]] (`[answers] bank_min_score`, default 0.85) · [[config-models]] (embeddings role) · [[Store database]]

## Tests

[[Test suite#test_answers_bank.py]] · [[Test suite#test_answers_flow.py]]

## Gotchas

- Embed the **question** only (`index=["question"]` on every `aput`, plus `text_fields` in the store config). With the misnamed config key the whole JSON value was embedded and a reworded question scored far lower.
- No dots in namespace labels: the model name is sanitised.
- High similarity is not the same question: "authorized to work in country A?" and "… in country B?" embed almost identically; `compatible()` stops that reuse.
- Switching the embeddings role starts a new namespace; `jobhunt answers reindex` copies answers over.
- Embedding calls are not counted in the LLM budget.

## Related

[[pkg-answers]] · [[answers-nodes]] · [[apply-driver]] · [[Store database]] · [[CLI reference#jobhunt answers reindex]] · [[Ch09-store-memory]]
