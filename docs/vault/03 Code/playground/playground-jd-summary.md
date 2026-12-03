---
type: module
tags: [jobhunt/module, jobhunt/playground, jobhunt/graph]
source: src/jobhunt/playground/jd_summary.py
milestone: M0
aliases: [playground/jd_summary.py, jobhunt.playground.jd_summary, jd_summary graph]
---

# playground/jd_summary.py

> **The M0 learning graph: summarise a job description with a fast model, let a judge send it back once if it is not grounded. Tiny, but it already uses most of the Graph API.**

## Purpose

The first graph of the project and the worked example for [[Ch01-langgraph-mental-model]]. It shows a state schema, a deterministic node, two LLM nodes with different model roles, [[Structured output]], a conditional edge, a loop with a counter, [[Runtime context]] and the daily [[LLM budget]]. It is not part of the pipeline. See [[JD summary (graph)]] for the graph view.

## Where it sits

- **Run by:** [[cli]] `jobhunt hello` ([[CLI reference#jobhunt hello]]) and Studio via `langgraph.json` ([[config-langgraph-json]]).
- **Calls:** [[core-context]] (`AppContext`, `get_services`), [[core-models]] (`achat("fast")`, `achat("judge")`), [[core-budget]] (`atrack`, `BudgetExceeded`).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `MAX_ATTEMPTS` | const | 2 summaries at most |
| `MAX_JD_CHARS` | const | 12,000 characters kept after cleaning |
| `JDSummary` | Pydantic model | title, seniority, must-have and nice-to-have skills, years, work mode, one line |
| `Grounding` | Pydantic model | `grounded`, `unsupported`, `feedback` |
| `JDSummaryState` | TypedDict | `jd_text`, `summary`, `verdict`, `attempts`, `error` |
| `clean(state)` | node | no LLM: normalise whitespace, cap length, reset counters |
| `summarize(state, runtime)` | async node | role `fast`, structured output; adds the judge's feedback on a retry |
| `judge(state, runtime)` | async node | role `judge`: is every field supported by the JD? |
| `after_judge(state)` | router | `END` on error, grounded, or out of tries; else `summarize` |
| `build()` | function | the **uncompiled** builder, with `context_schema=AppContext` |
| `graph` | compiled graph | `build().compile(name="jd_summary")`, no checkpointer, for Studio |

## How it works

```mermaid
flowchart LR
    S((START)) --> clean --> summarize --> judge
    judge -- grounded / out of tries / error --> E((END))
    judge -- not grounded --> summarize
```

## Design decisions

- [[ADR-001-graph-api]] — the Graph API, not the functional API.
- [[ADR-003-model-roles]] — a fast writer and a separate judge.
- [[ADR-008-llm-budget]] — every LLM call goes through the budget.

## Concepts used

[[StateGraph]] · [[State and reducers]] · [[Nodes and edges]] · [[Conditional edges]] · [[Runtime context]] · [[Structured output]] · [[LLM-as-judge]] · [[Evaluator-optimizer]] · [[Errors as data]] · [[Model roles]]

## Libraries

[[lib-langgraph]] · [[lib-langchain]] · [[lib-pydantic]] · [[lib-langchain-openai]]

## Config and data

`[models]` roles `fast` and `judge` in [[config-models]]; `OPENAI_API_KEY` in the [[env-file]].

## Tests

[[Test suite#test_jd_summary.py]] (routing, retry with feedback, budget error as data, with fake models).

## Gotchas

- `# LEARN:` field descriptions in a structured-output schema are sent to the model: they are prompt text.
- `# LEARN:` state holds plain dicts (`model_dump()`), not Pydantic objects, so it stays JSON-serialisable for a checkpointer.
- `# LEARN:` an expected failure (`BudgetExceeded`) becomes data in the state, and routing decides what happens. Raising would fail the whole run.
- `# LEARN:` a judge must grade against the **same contract** as the writer. The first live run failed because the writer was told to use "unknown" when a fact is not stated and the judge was not, so correct summaries were rejected.
- `# LEARN:` the `Literal` return annotation on `after_judge` tells LangGraph and the diagram where the edge can lead.

## Related

- [[JD summary (graph)]]
- [[Ch01-langgraph-mental-model]]
- [[pkg-playground]]
- [[LLM-as-judge]]
- [[Structured output]]
- [[Agent Server and Studio]]
