---
type: module
tags: [jobhunt/module, jobhunt/triage, jobhunt/state]
source: src/jobhunt/triage/state.py
milestone: M2
aliases: [triage/state.py, jobhunt.triage.state, TriageState, FitTask, JudgeTask, add_counts]
---
# triage-state

> State of the triage graph, the payloads of its three fan-outs, and a custom reducer that adds counts per key.

## Purpose
As in discover ([[ADR-011-postings-out-of-state]]), job descriptions and full assessments are **not**
carried in state: tasks get ids and hashes, read texts from the database, and the barrier nodes write
verdicts as they go. `FitTask` deliberately holds every field that changes the LLM's answer, because
the cache key is computed from it ([[ADR-015-llm-cache]]).

## Where it sits
Schemas for [[triage-graph]]; payloads built and consumed by [[triage-nodes]].

## Key contents
| Name | Kind | What it is |
|---|---|---|
| `add_counts(left, right)` | function (reducer) | `{"skipped": 12} + {"skipped": 3, "needs_me": 1}` → per-key sums |
| `JDTask` | TypedDict | `job_id`, `ats`, `token`, `ats_job_id` — one list-only JD to fetch |
| `FitTask` | TypedDict | `job_id`, `title`, `company`, `location`, `jd_hash`, `profile_hash`, `model` |
| `JudgeTask` | TypedDict (extends `FitTask`) | + `fit: dict`, `fit_score: int`, `judge_model: str` |
| `TriageInput` | TypedDict (`total=False`) | `limit`, `job_ids`, `retriage`, `llm` |
| `TriageOutput` | TypedDict | `run_id`, `summary` |
| `TriageState` | TypedDict | the graph state (below) |

## State keys (`TriageState`)
| Key | Type | Reducer | Set by / meaning |
|---|---|---|---|
| `limit` | `NotRequired[int]` | last value | input: at most N jobs, newest first; 0 = all |
| `job_ids` | `NotRequired[list[str]]` | last value | input: only these jobs |
| `retriage` | `NotRequired[bool]` | last value | input: also jobs decided under the current stamp |
| `llm` | `NotRequired[bool]` | last value | input; `select_jobs` overwrites with the effective value (input and `[triage.llm] enabled`) |
| `run_id` | `NotRequired[str]` | last value | `select_jobs` |
| `rules_version` | `NotRequired[str]` | last value | `select_jobs`: the verdict stamp |
| `profile_hash` | `NotRequired[str]` | last value | `select_jobs` ("" when LLM off) |
| `spent_at_start` | `NotRequired[float]` | last value | `select_jobs`: budget spent today before the run |
| `title_passed` | `NotRequired[list[str]]` | last value | `select_jobs`: job ids past the title gate |
| `need_jd` | `NotRequired[list[JDTask]]` | last value | `select_jobs` |
| `fit_tasks` | `NotRequired[list[FitTask]]` | last value | `apply_rules` |
| `borderline` | `NotRequired[list[JudgeTask]]` | last value | `review` |
| `jd_fetched` | `Annotated[list[dict], operator.add]` | **concatenate** | `fetch_jd`, `fetch_jd_failed` |
| `assessments` | `Annotated[list[dict], operator.add]` | **concatenate** | `assess_fit`, `assess_failed` |
| `judgements` | `Annotated[list[dict], operator.add]` | **concatenate** | `judge`, `judge_failed` |
| `counts` | `Annotated[dict[str, int], add_counts]` | **`add_counts`** | `select_jobs`, `apply_rules`, `review` |
| `summary` | `NotRequired[dict]` | last value | `finish` |

## Design decisions
- [[ADR-011-postings-out-of-state]] — small records, not texts, in state.
- [[ADR-015-llm-cache]] — `FitTask` is the cache key's input.

## Concepts used
[[State and reducers]] · [[Input and output schemas]] · [[Send fan-out]] · [[CachePolicy]]

## Libraries
[[lib-langgraph]] · [[lib-python-stdlib]] (`typing_extensions.TypedDict`, `operator`).

## Tests
[[Test suite#test_triage_graph.py]]

## Gotchas
- `# LEARN:` a **custom reducer** is any `(current, update) -> new` function; `add_counts` lets each node report its own numbers without knowing what the others counted ([[Ch05-llm-nodes]]).
- `finish` adds its judged counts to a copy of `counts` itself rather than returning them through the reducer, so the summary's numbers come from one place.

## Related
[[triage-graph]] · [[triage-nodes]] · [[pkg-triage]] · [[Triage (graph)]] · [[State and reducers]] · [[discover-state]]
