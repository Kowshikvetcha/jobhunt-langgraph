---
type: package
tags: [jobhunt/package, jobhunt/answers]
source: src/jobhunt/answers/__init__.py
milestone: M4
aliases: [answers, jobhunt.answers, screening answers]
---

# pkg-answers

> **Screening-question answers: confirmed facts, ported rules, a bank of your past answers (Store + vector search), LLM proposals checked by a judge, and ONE batched pause for what is left.**

## Purpose

Every application form asks questions; this package answers them without guessing. `__init__.py` holds only the package docstring (chapters 09 and 10). The subgraph runs as the `answers` and `answers_again` nodes of the [[Application (graph)]].

## Modules

| Note | File | Role |
|---|---|---|
| [[answers-graph]] | `answers/graph.py` | subgraph wiring |
| [[answers-state]] | `answers/state.py` | schemas, `AnswerItem`, `QuestionsReply` |
| [[answers-nodes]] | `answers/nodes.py` | collect, resolve (funnel), ask_you, save |
| [[answers-questions]] | `answers/questions.py` | Greenhouse API questions, standard questions |
| [[answers-resolvers]] | `answers/resolvers.py` | rules over facts, `match_option` |
| [[answers-facts]] | `answers/facts.py` | the `Facts` model |
| [[answers-bank]] | `answers/bank.py` | saved answers in the Store |
| [[answers-prompts]] | `answers/prompts.py` | proposal and judge prompts |
| [[answers-dates]] | `answers/dates.py` | absolute and relative dates |

## The funnel

```mermaid
flowchart LR
    Q[question] --> R[rules over facts] --> B[bank] --> L[fast proposes, judge checks] --> Y[ask you once]
```

Sensitive questions skip the similar-bank search and the LLM entirely.

## Design decisions

[[ADR-021-answer-bank-store]] · [[ADR-022-facts-and-sensitive-answers]] · [[ADR-023-answers-subgraph]] · [[ADR-036-naukri-apply-after-approval]]

## Concepts used

[[Rules-first funnel]] · [[Answer bank]] · [[Facts file]] · [[Batched interrupt]] · [[Subgraphs]] · [[Store]] · [[LLM-as-judge]]

## Tests

[[Test suite#test_answers_flow.py]] · [[Test suite#test_answers_resolvers.py]] · [[Test suite#test_answers_bank.py]] · [[Test suite#test_answers_dates.py]]

## Related

[[Answers (subgraph)]] · [[pkg-apply]] · [[pkg-tailor]] · [[Store database]] · [[data-facts]] · [[CLI reference#jobhunt answer]] · [[Ch09-store-memory]] · [[Ch10-subgraphs]] · [[Code MOC]]
