---
type: graph
tags: [jobhunt/graph, jobhunt/playground]
source: src/jobhunt/playground/jd_summary.py
milestone: M0
aliases: [jd_summary, hello graph]
---

# JD summary (graph)

> **The first, learning graph: clean a job description, summarise it with the fast model, have a judge check it is grounded, and retry once.**

## Purpose

Prove the stack end to end (models, structured output, budget, tracing, Studio) on something small before the real graphs ([[ADR-001-graph-api]]).

## Diagram

```mermaid
flowchart LR
    S((START)) --> clean --> summarize --> judge
    judge -- "not grounded, attempts < 2" --> summarize
    judge -- "grounded or out of attempts" --> E((END))
```

## State and nodes

`JDSummaryState(jd_text, summary, verdict, attempts, error)`.

| Node | What it does |
|---|---|
| `clean` | strips HTML and whitespace |
| `summarize` | fast model → `JDSummary`; `BudgetExceeded` becomes `error` |
| `judge` | judge model → `Grounding` |
| `after_judge` | conditional edge; `MAX_ATTEMPTS = 2` |

Module: [[playground-jd-summary]].

## How it is run

`jobhunt hello [--jd PATH]` ([[CLI reference#jobhunt hello]]); Studio graph `jd_summary`.

## ADRs, chapters, tests

[[ADR-001-graph-api]] · [[ADR-003-model-roles]] · [[ADR-008-llm-budget]] — [[Ch01-langgraph-mental-model]], [[Ch02-tooling]] — [[Test suite#test_jd_summary.py]]

## Related

- [[Graphs MOC]]
- [[pkg-playground]]
- [[LLM-as-judge]]
- [[Structured output]]
- [[Conditional edges]]
