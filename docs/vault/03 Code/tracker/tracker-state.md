---
type: module
tags: [jobhunt/module, jobhunt/tracker, jobhunt/state]
source: src/jobhunt/tracker/state.py
milestone: M8
aliases: [tracker/state.py, jobhunt.tracker.state, TrackerState, ClassifyTask]
---
# tracker-state

> State of the tracker graph: ids and small records only, never mail bodies.

## Purpose
As with postings in discover ([[ADR-011-postings-out-of-state]]), mail bodies stay out of state and
out of traces: `classify` reads each body from Gmail itself and writes its result to the database
([[ADR-038-mail-privacy]]).

## Where it sits
Schemas for [[tracker-graph]]; used by [[tracker-nodes]].

## Key contents
| Name | Kind | What it is |
|---|---|---|
| `TrackerInput` | TypedDict (`total=False`) | `days` (read this many days back instead of from the cursor), `limit` (max messages), `llm` (sort with the LLM) |
| `TrackerOutput` | TypedDict | `run_id`, `summary` |
| `ClassifyTask` | TypedDict | `Send` payload: `ids: list[str]` (one batch), `run_id` |
| `TrackerState` | TypedDict | the graph state (below) |

## State keys (`TrackerState`)
| Key | Type | Reducer | Set by |
|---|---|---|---|
| `days` | `NotRequired[int]` | last value | input |
| `limit` | `NotRequired[int]` | last value | input |
| `llm` | `NotRequired[bool]` | last value | input; `screen` writes the effective value |
| `run_id` | `NotRequired[str]` | last value | `fetch_mail` |
| `since_epoch` | `NotRequired[int]` | last value | `fetch_mail` |
| `until_epoch` | `NotRequired[int \| None]` | last value | `fetch_mail`: newest mail read (next run's cursor) |
| `fetched` | `NotRequired[int]` | last value | `fetch_mail` |
| `ignored` | `NotRequired[int]` | last value | `screen` |
| `chunks` | `NotRequired[list[list[str]]]` | last value | `screen`: batches of mail ids |
| `sorted` | `Annotated[list[dict], operator.add]` | **concatenate** | `classify`, `classify_failed`: `{id, status, category \| why}` per mail |
| `matched` | `NotRequired[list[dict]]` | last value | `match` |
| `summary` | `NotRequired[dict]` | last value | `finish` |

## Design decisions
[[ADR-038-mail-privacy]] · [[ADR-011-postings-out-of-state]]

## Concepts used
[[State and reducers]] · [[Input and output schemas]] · [[Send fan-out]]

## Libraries
[[lib-langgraph]] · [[lib-python-stdlib]]

## Tests
[[Test suite#test_tracker.py]]

## Gotchas
- `sorted` needs a reducer because the batches run in parallel in one super-step ([[Ch03-parallelism]]).

## Related
[[tracker-graph]] · [[tracker-nodes]] · [[pkg-tracker]] · [[Tracker (graph)]] · [[discover-state]] · [[triage-state]]
