# ADR-021: The answer bank is LangGraph's Store, searched by meaning behind a compatibility guard

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M4

## Context
Screening questions repeat across companies in different words. An answer you
give once should answer the same question on the next form, across threads
and processes. Similar-looking questions can need different answers
("authorized to work in India?" vs "... in the US?"), and a wrong reuse could
end up in a submitted application.

## Options considered
1. **A table in `jobhunt.db` with word-set matching**, as in the old pipeline (`similar_answer`). Misses rewordings ("how soon can you join" vs "notice period"); hand-tuned stop words.
2. **LangGraph's Store (`AsyncSqliteStore`) with an embedding index.** Built for cross-thread memory, available to every node as `runtime.store`, vector search inside SQLite (sqlite-vec).
3. **A separate vector database** (Chroma, pgvector). More moving parts for a few hundred short texts.

## Decision
Option 2, used conservatively.
- Namespace `("answers", <embedding model>)`; key = sha256 of the normalised question (16 hex chars). Saving the same question replaces its answer.
- Only the `question` field is embedded (`text_fields=["question"]` in the index config, `index=["question"]` on every `aput`).
- Lookup: exact key first; otherwise the best of 3 search hits, only if its score ≥ `answers.bank_min_score` (0.85) **and** `compatible()` holds (same numbers, same countries, same negation).
- Sensitive questions (legal, salary, self-identification) use the exact key only.
- The bank comes **after** rules over facts and **before** the LLM.
- Your answers are saved after the pause, in their own node (`save`).
- Switching the embeddings role starts a new namespace; `jobhunt answers reindex` copies the answers into it.

## Consequences
- Reworded questions are found; on real data, paraphrases scored 0.68–0.79 and identical wording 0.95–1.00, so 0.85 reuses only near-identical wording. Some questions are asked again once; none is answered from a different question.
- Each saved answer costs one embedding call (not counted in the LLM budget; cents per month).
- Opening the bank needs the embeddings provider's key, even for read-only commands that open the application graph.
- `state/store.db` is personal data: gitignored like the rest of `state/`.

## Links
- https://docs.langchain.com/oss/python/langgraph/persistence#memory-store
- `src/jobhunt/answers/bank.py`, `src/jobhunt/apply/driver.py` (`open_store`)
- `tests/test_answers_bank.py`, `docs/learn/09-store-memory.md`
