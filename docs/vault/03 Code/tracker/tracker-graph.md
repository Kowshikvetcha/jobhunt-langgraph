---
type: module
tags: [jobhunt/module, jobhunt/tracker, jobhunt/graph]
source: src/jobhunt/tracker/graph.py
milestone: M8
aliases: [tracker/graph.py, jobhunt.tracker.graph, tracker graph wiring]
---
# tracker-graph

> The wiring of the `tracker` graph: read new Gmail metadata, screen it by rules, classify job mail in parallel LLM batches, match it to applications in code, summarise.

## Purpose
Builds [[Tracker (graph)]] ([[ADR-037-tracker-rules-batched-llm-code-match]]). One-shot runs, no
checkpointer. All behaviour is in [[tracker-nodes]]; this file sets the LLM policies of `classify`.

## Where it sits
- Called by [[cli]] (`jobhunt track`, `stream_mode=["updates", "custom"]`, `max_concurrency = [tracker] max_concurrency`), [[runner]] (`step_track`, skipped without a Gmail token) and [[web-app]] (the console's track action).
- Studio: graph `tracker` via [[config-langgraph-json]] (reads your real Gmail).

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `LLM_RETRY` | const `RetryPolicy` | `max_attempts=2`, `initial_interval=5.0`, `retry_on=(NodeTimeoutError,)` (same as triage) |
| `LLM_TIMEOUT` | const `TimeoutPolicy` | `run_timeout=300` s |
| `build(retry=, timeout=)` | function | uncompiled builder over `TrackerState` with `TrackerInput` / `TrackerOutput` |
| `graph` | compiled graph | `build().compile(name="tracker")` |

## Nodes
| Node | Input | Policies |
|---|---|---|
| `fetch_mail` | state | — |
| `screen` | state | — |
| `classify` | `ClassifyTask` (Send payload) | `LLM_RETRY`, `LLM_TIMEOUT`, `error_handler=classify_failed` |
| `match` | state | — |
| `finish` | state | — |

## Edges and routing
`START -> fetch_mail -> screen`; `screen --route_classify--> [classify, match]`; `classify -> match -> finish -> END`.

```mermaid
flowchart LR
    S((START)) --> fetch_mail --> screen
    screen -- "Send x N batches" --> classify --> match
    screen -. "nothing to sort" .-> match
    classify -. "failed for good" .-> H["__error_handler__classify"] -- "goto" --> match
    match --> finish --> E((END))
```
Generated diagram: `docs/graphs/tracker.md`.

## Policies, and why
The provider SDK retries 429/5xx itself, so the graph retries only a hung batch. A batch that still fails is recorded by `classify_failed`: its mail stays `pending` and the run goes on ([[Ch06-models-judges-cost]]).

## Design decisions
[[ADR-037-tracker-rules-batched-llm-code-match]] · [[ADR-038-mail-privacy]] · [[ADR-012-fan-out-failures]]

## Concepts used
[[StateGraph]] · [[Send fan-out]] · [[Batched classification]] · [[RetryPolicy]] · [[TimeoutPolicy]] · [[Error handlers]] · [[Stream modes]] · [[Custom stream]]

## Libraries
[[lib-langgraph]]

## Config and data
`[tracker]`, `[gmail] token_path` ([[config-settings]], [[data-gmail-credentials]]).

## Tests
[[Test suite#test_tracker.py]]

## Gotchas
- Updates of parallel `Send` tasks stream as each task finishes, so `jobhunt track` prints each batch the moment it is done ([[Ch15-classification-streaming]]).

## Related
[[Tracker (graph)]] · [[tracker-nodes]] · [[tracker-state]] · [[pkg-tracker]] · [[Ch15-classification-streaming]] · [[CLI reference#jobhunt track]] · [[Runbook - tracking replies]]
