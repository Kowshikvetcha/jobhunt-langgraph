---
type: adr
tags: [jobhunt/adr, jobhunt/answers]
source: docs/decisions/ADR-021-answer-bank-store.md
milestone: M4
aliases: [ADR-021, "ADR 021", Answer bank decision]
---

# ADR-021: The answer bank is LangGraph's Store, searched by meaning behind a compatibility guard

> **Your answers live in `AsyncSqliteStore` under `("answers", <embedding model>)`, keyed by a hash of the normalised question; a reworded question is reused only at score ≥ 0.85 *and* when `compatible()` holds; sensitive questions match the exact key only.**

## Status
Accepted · **M4** · 2026-11-29

## Context
- Screening questions repeat across companies in different words; an answer given once should answer the same question next time, across threads and processes.
- Similar-looking questions can need different answers (work authorisation for country A vs country B); a wrong reuse could end up in a submitted application.

## Decision
- **Option 2, used conservatively.** Namespace `("answers", <embedding model>)`; key = sha256 of the normalised question (16 hex chars); saving the same question replaces its answer.
- Only the `question` field is embedded (`text_fields=["question"]` in the index config, `index=["question"]` on every `aput`).
- **Lookup:** exact key first; otherwise the best of 3 hits, only if score ≥ `answers.bank_min_score` (0.85) **and** `compatible()` (same numbers, same countries, same negation).
- **Sensitive** questions (legal, salary, self-identification) use the exact key only.
- Order: after rules over facts, before the LLM. Your answers are saved after the pause, in their own `save` node.
- Switching the embeddings role starts a new namespace; `jobhunt answers reindex` copies answers across.

## Alternatives considered
| Option | Verdict |
|---|---|
| A table with word-set matching (old `similar_answer`) | misses rewordings; hand-tuned stop words |
| **LangGraph Store with an embedding index** (chosen) | cross-thread memory, `runtime.store` in every node, sqlite-vec search in SQLite |
| A separate vector DB (Chroma, pgvector) | more moving parts for a few hundred short texts |

## Consequences / trade-offs
- On real data paraphrases scored 0.68–0.79 and identical wording 0.95–1.00, so 0.85 reuses only near-identical wording: some questions are asked once more, none answered from a different question.
- Each saved answer costs one embedding call (outside the LLM budget).
- Opening the bank needs the embeddings provider's key, even for read-only commands that open the application graph.
- `state/store.db` is personal data (gitignored).

## Where in the code
- [[answers-bank]] — `namespace`, `bank_key`, `compatible`, `lookup`, `save`
- [[apply-driver]] — `open_store` (index config), `open_graph` (`compile(store=...)`)
- [[answers-nodes]] — `resolve_question`, `save`
- [[Store database]]
- [[Test suite#test_answers_bank.py]]

## Concepts
- [[Store]] · [[Embedding index]] · [[Answer bank]]
- [[Fail closed]] — a miss asks you; a wrong reuse is what's prevented

## Related ADRs
- [[ADR-022-facts-and-sensitive-answers]] — facts come before the bank
- [[ADR-023-answers-subgraph]] — where lookups happen
- [[ADR-009-sqlite]] — the Store's file
- [[ADR-036-naukri-apply-after-approval]] — the drawer may use bank answers

## Related
- [[Decisions MOC]]
- [[Ch09-store-memory]]
- [[Answers (subgraph)]]
- [[CLI reference#jobhunt answers list]]
- [[CLI reference#jobhunt answers reindex]]
