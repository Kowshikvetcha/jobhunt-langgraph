---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn]
source: docs/learn/00-roadmap.md
milestone: M0
aliases: ["Chapter 00", "00 — Roadmap", Roadmap]
---

# Ch00 — Roadmap: what you build, and what each step teaches

> **The project rebuilds a rules-only job pipeline on LangGraph one milestone at a time (M0 → M10); each milestone ships runnable code, tests, a chapter and ADRs.**

## The problem
You want to learn LangGraph on something real, not a toy. The roadmap orders the work so each milestone needs exactly one or two new ideas, and each idea is proven by code you can run.

## Concepts taught
- [[Workflow vs agent]] — the big picture: fixed code paths with LLMs as nodes; exactly one agent (the M6c form reader).
- [[StateGraph]] — the shape every milestone builds on.
- Milestone map (concepts per milestone):

| # | You build | Key concepts | Chapter |
|---|---|---|---|
| M0 | setup, model roles, budget, privacy guards, JD-summary graph with a judge loop | [[StateGraph]], [[Conditional edges]], [[Runtime context]], [[Structured output]], [[LLM-as-judge]] | [[Ch01-langgraph-mental-model]], [[Ch02-tooling]] |
| M1 | Discover graph | [[Send fan-out]], [[State and reducers]], [[max_concurrency]], [[RetryPolicy]], [[TimeoutPolicy]], [[Error handlers]] | [[Ch03-parallelism]], [[Ch04-reliability]] |
| M2 | Triage graph | [[CachePolicy]], [[Model roles]], [[Rules-first funnel]] | [[Ch05-llm-nodes]], [[Ch06-models-judges-cost]] |
| M3 | Application thread per attempt | [[Checkpointer]], [[Threads]], [[Durability]], [[Time travel]], [[Interrupts]], [[Leases]] | [[Ch07-checkpoints-threads]], [[Ch08-interrupts]] |
| M4 | Answer bank | [[Store]], [[Embedding index]], [[Subgraphs]], [[Batched interrupt]] | [[Ch09-store-memory]], [[Ch10-subgraphs]] |
| M5 | Tailor subgraph | [[Evaluator-optimizer]], [[State mapping]], [[Reversible masking]] | [[Ch11-workflow-patterns]] |
| M6a | Greenhouse dry-run fill | [[Launch vs attach]], [[Read-back]], [[Route interception]] | [[Ch12-browser-nodes]] |
| M6b | Live submit | [[At most once]], [[Write-ahead record]], [[Partial unique index]], [[Permission in context]] | [[Ch13-side-effects]] |
| M6c | Other ATS forms, form agent, hand-off | [[create_agent]], [[Tools and ToolRuntime]], [[ToolStrategy]], [[Agent middleware]] | [[Ch14-agents]] |
| M7 | Naukri | [[Idle timeout and heartbeat]], [[Custom stream]] | Ch04 §7, Ch08 §8, Ch12 §7, Ch13 §10 |
| M8 | Tracker over Gmail | [[Batched classification]], [[Stream modes]] | [[Ch15-classification-streaming]] |
| M9 | Daily run + web console | [[Resume requests queue]], [[Agent Server and Studio]] | [[Ch16-serving-graphs]] |
| M10 | Evaluations + polish | [[LangSmith evaluations]], [[Saturated eval set]] | [[Ch17-evaluating-llm-systems]] |

## In this repo
- Every milestone ends with a graph note: [[JD summary (graph)]] (M0), [[Discover (graph)]] (M1), [[Triage (graph)]] (M2), [[Application (graph)]] (M3+), [[Answers (subgraph)]] (M4), [[Tailor (subgraph)]] (M5), [[Form agent]] (M6c), [[Tracker (graph)]] (M8), [[Daily run]] and [[Web console]] (M9).
- Code entry points: [[cli]] and [[runner]].

## How each chapter is shaped
1. **The problem** — what the pipeline needs now.
2. **The concept** — the LangGraph idea that solves it, with official doc links.
3. **In this repo** — exact files and functions.
4. **Gotchas we hit** — what went wrong or surprised us.
5. **Try it** — commands and small experiments.

## Gotchas we hit
None of its own; the roadmap's point is that the project is **mostly workflow** on purpose — searching, filtering and submitting must be predictable and auditable.

## Try it
- First run the setup: [[Runbook - first-time setup]], then [[CLI reference#jobhunt init]] and [[CLI reference#jobhunt doctor]].

## ADRs
- [[ADR-002-hybrid-workflow]] — why mostly workflow
- [[ADR-033-form-agent-constrained-reader]] — why the one agent only reads

## Next chapter
→ [[Ch01-langgraph-mental-model]]

## Related
- [[Learn MOC]]
- [[Milestones and timeline]]
- [[Decisions MOC]]
- [[Concepts MOC]]
- [[Glossary]]
