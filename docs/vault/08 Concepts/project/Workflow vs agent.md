---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/agents]
source: src/jobhunt/apply/form_agent.py, src/jobhunt/tailor/graph.py
milestone: M0
aliases: [hybrid workflow, workflow patterns, mostly workflow]
---
# Workflow vs agent

> **In one sentence:** in a **workflow** code decides every step and LLMs work inside fixed nodes; in an **agent** the model picks the next step in a loop with tools — jobhunt is deliberately mostly workflow, with exactly one agent.

## Why it matters here
Searching, filtering and submitting must be predictable and auditable. An agent fits only a task whose steps depend on what it finds ([[ADR-002-hybrid-workflow]]).

## How jobhunt uses it
| Pattern (LangGraph docs) | Here |
|---|---|
| prompt chaining | [[Tailor (subgraph)]] load → rewrite → check → compose → render; [[JD summary (graph)]] |
| routing | triage verdict routes; `route_after_load` |
| parallelization | discover `Send`; `tailor` ∥ `answers` per application |
| orchestrator–worker | answers: one `resolve` per question |
| [[Evaluator-optimizer]] | tailor; the M0 toy |
| **agent** | the [[Form agent]] ([[create_agent]]), only when code cannot read a form |

- The agent runs inside a node, only after code gives up, with read-only tools; its result returns to the workflow as data ([[ADR-033-form-agent-constrained-reader]]).

## The shape
```text
workflow: read_form (code) ──every field named──> answers ──> fill_form
                    └──unlabelled──> form agent (reads only) ──checked reading──┘
```

## Gotchas
- On the real Lever, Ashby and Workable forms checked in M6c, code alone named every required field: 0 model calls.

## Learn more
[[Ch00-roadmap]] · [[Ch11-workflow-patterns]] · [[Ch14-agents]] · [[ADR-002-hybrid-workflow]]

## Related
[[create_agent]] · [[Form agent]] · [[Evaluator-optimizer]] · [[Rules-first funnel]] · [[System architecture]]
