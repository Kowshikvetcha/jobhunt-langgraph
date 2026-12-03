---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook, jobhunt/debugging]
source: langgraph.json, src/jobhunt/core/tracing.py
milestone: M0
aliases: [Studio, Debugging, langgraph dev]
---

# Runbook - Studio and debugging

> **Look inside a graph: LangGraph Studio for HTTP/LLM graphs, `history` for application threads, LangSmith traces, and the failure snapshots.**

## Studio

1. `uv run langgraph dev` — serves the graphs in `langgraph.json` (jd_summary, discover, triage, application, answers, tailor, tracker, loop_probe) and opens Studio.
2. Pick a graph, give input, step through nodes and state.
3. Studio graphs use real HTTP and LLMs and write the real database; triage has no LLM cache there.
4. **Browser nodes cannot run under `langgraph dev` on Windows**: it uses the Selector event loop, Playwright needs Proactor ([[Loop probe (graph)]], [[ADR-005-async-first]]). Debug applications from the CLI.

## Other tools

| Need | Use |
|---|---|
| a thread's past states | `jobhunt history APP`, `--at CHECKPOINT` ([[Time travel]]) |
| live node updates | the CLI streams `updates` + `custom` |
| full LLM traces | `JOBHUNT_TRACING=1` + `LANGSMITH_API_KEY` ([[LangSmith tracing]]) |
| a failed browser step | the failure snapshot (screenshot + HTML) in the artifacts folder ([[Failure snapshot]]) |
| current diagrams | `jobhunt diagrams` → `docs/graphs/` |
| why a job got its verdict | `jobhunt show JOB` |

## Safety notes

- Traces contain masked prompts; keep tracing off unless you need it ([[ADR-007-tracing]]).
- Don't run a live application from Studio.

## Related

- [[Agent Server and Studio]]
- [[config-langgraph-json]]
- [[lib-langgraph-cli]]
- [[core-tracing]]
- [[Runbook - troubleshooting]]
- [[Operations MOC]]
