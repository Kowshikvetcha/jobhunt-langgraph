---
type: module
tags: [jobhunt/module, jobhunt/answers, jobhunt/graph]
source: src/jobhunt/answers/graph.py
milestone: M4
aliases: [answers/graph.py, jobhunt.answers.graph, answers subgraph wiring]
---

# answers-graph

> **Wiring of the answers subgraph: every question of one form answered in parallel, or asked of you in ONE pause.**

## Purpose

Builds the `answers` StateGraph. It is used as a **node** of the application graph twice (`answers` and `answers_again` in [[apply-graph]]), compiled without a checkpointer of its own: inside a checkpointed parent it is saved in the parent's thread, and its pause pauses the parent. Overview: [[Answers (subgraph)]].

## Where it sits

- Added as a node by [[apply-graph]]; served alone in Studio via [[config-langgraph-json]] (`graph`); drawn by `jobhunt diagrams`.
- Nodes in [[answers-nodes]]; schemas in [[answers-state]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `build()` | function | `StateGraph(AnswersState, context_schema=AppContext, input_schema=AnswersInput, output_schema=AnswersOutput)` with the four nodes |
| `graph` | const | `build().compile(name="answers")` for Studio and diagrams; the application compiles its own copies |

## Nodes and edges

| Node | Body | Notes |
|---|---|---|
| `collect_questions` | `collect_questions` | from the page reading, Naukri, Greenhouse's API or standard questions |
| `resolve` | `resolve_question` | one task per question (`Send`); never pauses |
| `ask_you` | `ask_you` | the one **interrupt** (`kind: "questions"`) |
| `save` | `save` | your answers into the bank; builds the output |

Edges: START → `collect_questions` → `route_questions` (a list of `Send("resolve", ResolveTask)` or `"ask_you"` when there are no questions) → `resolve` → `ask_you` → `save` → END. No retry, timeout or cache policies.

```mermaid
flowchart LR
    S((START)) --> collect_questions
    collect_questions -- "Send x N" --> resolve
    collect_questions -. "no questions" .-> ask_you
    resolve --> ask_you{{"ask_you (one pause)"}}
    ask_you --> save --> E((END))
```

Generated drawing: `docs/graphs/answers.md`; expanded inside the application in `docs/graphs/application_xray.md` (node ids rewritten to `answers__save`).

## Design decisions

[[ADR-023-answers-subgraph]] · [[ADR-021-answer-bank-store]] · [[ADR-022-facts-and-sensitive-answers]] · [[ADR-036-naukri-apply-after-approval]] (`answers_again`)

## Concepts used

[[Subgraphs]] · [[Send fan-out]] · [[Batched interrupt]] · [[Input and output schemas]] · [[Interrupts]] · [[Store]] · [[Rules-first funnel]]

## Libraries

[[lib-langgraph]]

## Tests

[[Test suite#test_answers_flow.py]] · [[Test suite#test_naukri_flow.py]]

## Gotchas

- The pause is not inside `resolve`: interrupts in parallel `Send` tasks would each pause separately; collecting first and asking once gives you one list.
- No questions, no pause: `ask_you` returns without calling `interrupt()`.

## Related

[[pkg-answers]] · [[answers-nodes]] · [[answers-state]] · [[apply-graph]] · [[Answers (subgraph)]] · [[Ch10-subgraphs]] · [[Ch09-store-memory]]
