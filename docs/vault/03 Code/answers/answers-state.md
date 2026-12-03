---
type: module
tags: [jobhunt/module, jobhunt/answers, jobhunt/state]
source: src/jobhunt/answers/state.py
milestone: M4
aliases: [answers/state.py, jobhunt.answers.state, AnswersState, AnswerItem, QuestionsReply]
---

# answers-state

> **The answers subgraph's own state: what crosses the boundary with the application thread, and what stays inside.**

## Purpose

A subgraph has its own state schema. Added to the application graph as a node, it receives only the parent keys named in its **input schema** (`job_id`, `job`, `channel`, `reading`) and returns only the keys in its **output schema** (`answers`). The questions, the per-question results and your replies stay inside the subgraph.

## Where it sits

Schema of [[answers-graph]]; read and written by [[answers-nodes]]; the parent side is [[apply-state]]. `Question` comes from [[answers-questions]].

## Key contents

| Name | Kind | What it holds |
|---|---|---|
| `AnswerItem` | TypedDict | one resolved question: `id`, `label`, `kind`, `required`, `options`, `section`, `status` (`ok` / `ask` / `skip`), `answer` (str, list or None), `source` (`facts:…`, `bank (0.91)`, `llm (checked)`, `you` …), `detail` (evidence or why asked), `order` |
| `QuestionsReply` | pydantic | the pause's `response_schema`: `answers: dict[str, str \| list[str]]`, `abandon: bool` (give up this application) |
| `AnswersInput` | TypedDict | `job_id`, `job`, `channel`, `reading` (NotRequired, M6c) |
| `AnswersOutput` | TypedDict | `answers` |
| `ResolveTask` | TypedDict | the payload of each `Send("resolve", ...)`: `question`, `job`, `order` |

## `AnswersState` keys

| Key | Type | Reducer | Written by |
|---|---|---|---|
| `job_id`, `job`, `channel` | str / dict / str | last value | input from the parent |
| `reading` | dict (NotRequired) | last value | input from the parent |
| `questions` | `list[Question]` | last value | `collect_questions` |
| `question_source` | str | last value | `collect_questions` (where the questions came from) |
| `from_page` | bool | last value | `collect_questions` (question ids are the page's field keys) |
| `resolved` | `list[AnswerItem]` | **`operator.add`** | each parallel `resolve` task appends one item |
| `given` | dict | last value | `ask_you` (your validated answers by question id) |
| `abandoned` | bool | last value | `ask_you` |
| `answers` | dict | last value | `save` — the only key returned to the parent |

The `operator.add` reducer on `resolved` is what lets N parallel `Send` tasks write to the same key in one super-step.

## Design decisions

[[ADR-023-answers-subgraph]] — input/output schemas, one batched pause.

## Concepts used

[[Input and output schemas]] · [[State and reducers]] · [[Send fan-out]] · [[Subgraphs]] · [[Batched interrupt]]

## Libraries

[[lib-langgraph]] · [[lib-pydantic]]

## Tests

[[Test suite#test_answers_flow.py]]

## Gotchas

- `# LEARN:` everything not in the output schema stays in the subgraph's checkpoint namespace; the parent never sees `resolved` or `given`.

## Related

[[pkg-answers]] · [[answers-graph]] · [[answers-nodes]] · [[answers-questions]] · [[apply-state]] · [[Ch10-subgraphs]]
