---
type: module
tags: [jobhunt/module, jobhunt/triage]
source: src/jobhunt/triage/verdict.py
milestone: M2
aliases: [triage/verdict.py, jobhunt.triage.verdict, fit_score, llm_outcome]
---
# triage-verdict

> From an LLM fit assessment to a score and an outcome, in plain code, no model.

## Purpose
The "code decides" half of [[ADR-014-rules-first-llm-facts]]: the model extracted facts
([[triage-prompts]]); this module turns them into a number and a verdict you can recompute and audit.

## Where it sits
Called by `review` in [[triage-nodes]] and by `assess_case` in [[triage-evaluation]]. Thresholds come from `TriageLLM` ([[core-settings]]).

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `MET_VALUE` | dict | yes = 1.0, partial = 0.5, no = 0.0 |
| `DEALBREAKER_CAP` | const 25 | max score with any dealbreaker |
| `fit_score(assessment)` | function | `100 × (0.8 × must coverage + 0.2 × nice coverage)`, rounded; capped at 25 with a dealbreaker |
| `Outcome` | literal | `qualified / skipped / borderline` |
| `llm_outcome(score, assessment, llm)` | function | `(outcome, reason code)` |

## How it works
- If one importance class is empty, the other's coverage stands in for it; with no requirements at all the score is 50 ("nothing to measure: let the judge look").
- `llm_outcome`: dealbreaker → `skipped / llm_dealbreaker`; score ≥ `qualify_at` (70) → `qualified / llm_fit`; score < `skip_below` (45) → `skipped / llm_low_fit`; else `borderline / llm_borderline` → judge (or you, if `judge_borderline = false`).

## Design decisions
[[ADR-014-rules-first-llm-facts]]

## Concepts used
[[Rules-first funnel]] · [[LLM-as-judge]] · [[Structured output]]

## Config and data
`[triage.llm] qualify_at`, `skip_below` (validated `skip_below <= qualify_at`), `judge_borderline` ([[config-settings]], [[data-preferences]]).

## Tests
[[Test suite#test_triage_scoring.py]] — `test_fit_score`, `test_dealbreaker_caps_score_and_skips`, `test_thresholds`, `test_skip_below_must_not_exceed_qualify_at`.

## Gotchas
- Changing a threshold changes the verdict stamp, so every job is re-checked, but LLM answers come from the cache: only verdicts move, for $0 ([[Ch05-llm-nodes]]).
- The borderline band (45–69) is where the judge, and ~90% of LLM cost, goes ([[Ch06-models-judges-cost]]).

## Related
[[triage-prompts]] · [[triage-nodes]] · [[triage-evaluation]] · [[pkg-triage]] · [[ADR-014-rules-first-llm-facts]] · [[Ch05-llm-nodes]]
