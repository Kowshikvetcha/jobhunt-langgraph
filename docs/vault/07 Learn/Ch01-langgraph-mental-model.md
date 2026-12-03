---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn]
source: docs/learn/01-langgraph-mental-model.md
milestone: M0
aliases: ["Chapter 01", "01 — The LangGraph mental model"]
---

# Ch01 — The LangGraph mental model

> **State, nodes, edges, super-steps, compile-then-run, runtime context, structured output and a judge loop — all on the tiny `jd_summary` graph.**

## The problem
Every later stage is a sequence of steps that share data, branch, sometimes loop ("the judge rejected it, try again"), and call LLMs in some steps only. That *shape* must be explicit so it can be tested, drawn, paused, resumed and traced.

```mermaid
flowchart LR
    S((START)) --> clean --> summarize --> judge
    judge -- "grounded, or out of tries" --> E((END))
    judge -- "not grounded" --> summarize
```

## Concepts taught
- [[StateGraph]] — the builder; `compile()` validates wiring and returns a runnable.
- [[State and reducers]] — a `TypedDict` schema; nodes return *partial updates*; default reducer replaces. Keep state JSON-friendly (`model_dump()`).
- [[Nodes and edges]] — any function `state -> update`; sync and async mix; I/O nodes are async.
- [[Conditional edges]] — a routing function returns the next node; a loop is an edge pointing back, always bounded (`MAX_ATTEMPTS`, with `recursion_limit` as last resort).
- [[Super-step]] — ready nodes run together, updates applied together, transactional.
- [[Runtime context]] — per-run dependencies (`AppContext`), not checkpointed; state vs context vs config.
- [[Structured output]] — `with_structured_output(Schema)`; field descriptions are part of the prompt.
- [[LLM-as-judge]] — a different role checks the writer; the smallest [[Evaluator-optimizer]].
- [[Errors as data]] — raise for bugs, return data for expected failures (budget stop).

## In this repo
- [[playground-jd-summary]] — `clean`, `summarize`, `judge`, `after_judge`, `build()`
- [[core-context]] — `AppContext`, `get_services()`
- [[core-models]] — a role becomes a model (`achat`)
- [[core-budget]] — counting tokens with a callback (`atrack`)
- [[Test fakes and fixtures]] — fake models that support structured output
- [[Test suite#test_jd_summary.py]] — a node alone, the loop, the budget stop
- Graph overview: [[JD summary (graph)]]

## Gotchas we hit
- **Fakes and structured output:** `GenericFakeChatModel` has no `bind_tools`; the repo's fake adds a no-op one and replies with a schema-shaped tool call.
- **Check the budget before building the client:** a missing API key fails at client creation, so the model is built inside `budget.atrack(...)`.
- **The judge must grade against the writer's contract:** the writer was told to use `unknown`, the judge wasn't, so the loop ran out of attempts. Write the rubric once, give it to both.
- **The judge catches real inferences:** "mid" seniority inferred from "3+ years" was rejected, rewritten as `unknown`, accepted.
- **Blocking I/O in async nodes:** building a client reads certificate files; `langgraph dev` flags it, so nodes use `await models.achat(role)`.

## Try it
- [[CLI reference#jobhunt hello]] — run the graph (needs an API key in `.env`)
- [[CLI reference#jobhunt budget]] — what it cost
- [[CLI reference#jobhunt diagrams]] — regenerate `docs/graphs/*.md`
- `uv run pytest tests/test_jd_summary.py -v`
- Experiments: set `MAX_ATTEMPTS = 1` and see the loop test fail; point `judge` at another provider in `data/models.toml`; add a `classify_seniority` node and redraw.

## ADRs
- [[ADR-001-graph-api]] · [[ADR-003-model-roles]] · [[ADR-005-async-first]] · [[ADR-008-llm-budget]]

## Next chapter
→ [[Ch02-tooling]]

## Related
- [[Learn MOC]]
- [[Ch00-roadmap]]
- [[JD summary (graph)]]
- [[lib-langgraph]]
- [[Glossary]]
