---
type: graph
tags: [jobhunt/graph, jobhunt/answers]
source: src/jobhunt/answers/graph.py, src/jobhunt/answers/nodes.py, src/jobhunt/answers/state.py
milestone: M4
aliases: [answers subgraph, answers graph]
---

# Answers (subgraph)

> **Answer every screening question in parallel — rules and facts first, then the answer bank, then an LLM proposal checked by a judge — and ask you only what is left, in one pause.**

## Purpose

Never invent an answer, and never ask the same question twice. Sensitive questions come only from the facts file; what you answer is saved in the [[Answer bank]] and reused when a later question is similar enough (`bank_min_score` 0.85).

## Diagram

```mermaid
flowchart LR
    S((START)) --> collect_questions
    collect_questions -- "Send × N" --> resolve
    collect_questions -. "nothing to resolve" .-> ask_you
    resolve --> ask_you
    ask_you -- "interrupt: questions" --> ask_you
    ask_you --> save --> E((END))
```

## State

[[answers-state]]: `AnswersInput(job_id, job, channel, reading)`, `AnswersOutput(answers)`; internal `questions`, `question_source`, `from_page`, `resolved: Annotated[list, operator.add]`, `given`, `abandoned`. It has no checkpointer of its own: it saves into the parent's thread ([[Subgraphs]]).

## Nodes

| Node | What it does | Module |
|---|---|---|
| `collect_questions` | questions from the form reading (or the ATS API) | [[answers-questions]] |
| `route_questions` | one `Send("resolve")` per question, else `ask_you` | [[answers-nodes]] |
| `resolve` | `rules_then_bank` (facts, date rules, bank lookup) → `propose_and_check` (fast model `Proposal` + judge `AnswerCheck`) → `_finalize` (fit the answer to the field's options) | [[answers-resolvers]], [[answers-facts]], [[answers-dates]], [[answers-bank]], [[answers-prompts]] |
| `ask_you` | one `interrupt(kind="questions")` for every open question; `QuestionsReply(answers, abandon)`; re-asks until valid | [[answers-nodes]] |
| `save` | writes your answers to the bank (key = question hash) | [[answers-bank]] |

## Policies

LLM steps run under the daily [[LLM budget]]; with `[answers] llm = false` unresolved questions go straight to you. A judge that does not approve leaves the question open ([[Fail closed]]).

## Interrupts and checkpointing

One [[Batched interrupt]] (kind `questions`), resumed with `jobhunt answer APP --set ID=ANSWER` or the console form. The parent thread holds the checkpoint.

## How it is run

Only as the `answers` and `answers_again` nodes of the [[Application (graph)]]; Studio graph `answers` for inspection. Bank maintenance: `jobhunt answers list|add|delete|import|reindex` ([[CLI reference#jobhunt answers list]]).

## Data

[[Store database]] (embedding index on `question`, [[Embedding index]]), [[data-facts]].

## ADRs

[[ADR-021-answer-bank-store]] · [[ADR-022-facts-and-sensitive-answers]] · [[ADR-023-answers-subgraph]]

## Chapters

[[Ch09-store-memory]] · [[Ch10-subgraphs]]

## Tests

[[Test suite#test_answers_flow.py]] · [[Test suite#test_answers_bank.py]] · [[Test suite#test_answers_resolvers.py]] · [[Test suite#test_answers_dates.py]]

## Related

- [[Graphs MOC]]
- [[Application (graph)]]
- [[pkg-answers]]
- [[Answer bank]]
- [[Facts file]]
- [[Store]]
