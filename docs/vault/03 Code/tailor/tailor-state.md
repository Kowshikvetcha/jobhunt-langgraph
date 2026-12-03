---
type: module
tags: [jobhunt/module, jobhunt/tailor, jobhunt/state]
source: src/jobhunt/tailor/state.py
milestone: M5
aliases: [tailor/state.py, jobhunt.tailor.state, TailorState]
---

# tailor-state

> **The tailor subgraph's private working state: masked master view, drafts, findings and the round counter.**

## Purpose

The application thread shares no keys with this graph. Its `tailor` node ([[apply-nodes]]) **calls** the graph and maps state both ways: `{job_id, job}` in, `{tailored}` out. Everything else lives only inside one tailoring run, saved in the application thread under the `tailor:<task id>` checkpoint namespace. Only **masked** résumé text (`[private-N]` placeholders) is ever in this state; real values return only when files are written.

## Where it sits

Schema of [[tailor-graph]]; written by [[tailor-nodes]].

## Schemas

| Name | Keys |
|---|---|
| `TailorInput` | `job_id: str`, `job: dict` (title, company for the prompt and file name) |
| `TailorOutput` | `tailored: dict` |

## `TailorState` keys

| Key | Type | Reducer | Written by | Holds |
|---|---|---|---|---|
| `job_id`, `job` | str / dict | last value | input | the job |
| `master` | dict | last value | `load_master` | masked master view: sha, summary `s1`, roles `r1…` with bullets `r1.b1…`, skills, text |
| `keywords` | list[str] | last value | `load_master` | the job's top keywords, ranked |
| `vocabulary` | list[str] | last value | `load_master` | terms the checks watch for |
| `projects` | list[dict] | last value | `load_master` | chosen projects |
| `stack_line` | str \| None | last value | `load_master` | "Core stack for this role" line |
| `coverage_before` | dict | last value | `load_master` | keyword coverage of the master |
| `fallback` | str | last value | `load_master` | why no LLM is used ("" = it is) |
| `round` | int | last value | `load_master` (0), `rewrite` (+1) | rewrites done |
| `max_rounds` | int | last value | `load_master` | the loop bound, fixed at the start |
| `draft` | dict \| None | last value | `rewrite` | latest draft with citations |
| `problems` | list[dict] | last value | `check` | findings `{item, kind, message}` on the latest draft |
| `stopped` | str | last value | `rewrite`, `check` | why the loop ended early |
| `checks` | list[dict] | **`operator.add`** | `check` | one line per round: round, by (rules / judge), count, kinds |
| `final` | dict | last value | `compose` | checked / repaired content or the baseline |
| `tailored` | dict | last value | `load_master` (missing / invalid), `render` | the output |

## Design decisions

[[ADR-026-subgraph-called-from-node]] · [[ADR-027-reversible-masking]] · [[ADR-024-tailor-evaluator-optimizer]]

## Concepts used

[[State mapping]] · [[Input and output schemas]] · [[State and reducers]] · [[Reversible masking]] · [[Evaluator-optimizer]]

## Libraries

[[lib-langgraph]]

## Tests

[[Test suite#test_tailor_graph.py]]

## Related

[[pkg-tailor]] · [[tailor-graph]] · [[tailor-nodes]] · [[apply-state]] · [[apply-nodes]] · [[Ch11-workflow-patterns]]
