---
type: adr
tags: [jobhunt/adr, jobhunt/evals]
source: docs/decisions/ADR-041-evaluations.md
milestone: M10
aliases: [ADR-041, "ADR 041", Evaluations decision]
---

# ADR-041: Evaluations — fictional labelled suites, production targets, code evaluators, LangSmith's harness local-first

> **`jobhunt eval [fit|answers|mail]` runs LangSmith's `aevaluate` over fictional cases against the production functions, with code evaluators; local by default (no network), uploaded with `--langsmith`; every run saved and compared.**

## Status
Accepted · **M10** · 2026-12-01

## Context
- Three steps judge with an LLM: triage fit, answer proposals, mail sorting. M2 had a ten-case triage set (`eval-triage`); the plan asked for LangSmith datasets and evaluators.
- No LangSmith key was configured, and personal data must never reach a dataset.

## Decision
- **Option 3.** `jobhunt eval [fit|answers|mail] [--langsmith] [--batch N] [--repeat N]`.
- **Cases are fictional** (the candidate of `samples/profile.example.md`, example.com addresses), in `samples/`.
- **Targets call the production code path** (`assess_case`, `propose_and_check`, `sort_texts`, split out of their nodes for this).
- **Code evaluators**; summary metrics chosen by the cost of the mistake (false-answer rate apart from accuracy; recall per mail category; labelled-only accuracy for fit).
- **Local runs reach no network:** `upload_results=False`, `disable_evaluator_tracing=True`, target run with tracing off; a test fails on any request.
- **Every run saved** in `state/evals/<suite>/` (prompt versions, models, batch size, cost) and compared with the previous (flipped cases).
- `--langsmith`: `jobhunt-<suite>` datasets created once, new cases added by id; experiments with metadata; the client carries the anonymizer.

## Alternatives considered
| Option | Verdict |
|---|---|
| LangSmith only | a key for every run; every run is an upload |
| A home-made harness | re-builds LangSmith's evaluator API |
| **`aevaluate`, local by default** (chosen) | same targets/evaluators, local or uploaded |

## Consequences / trade-offs
- A prompt or model change is measured in about a minute for ~$0.02.
- The first run scored 100 % everywhere: the sets are regression guards now and need harder cases.
- Not covered yet: the tailor's writer and judge, the form agent.

## Where in the code
- [[evals-harness]] — `run_suite`, `sync_dataset`, `compare`
- [[evals-suites]] — evaluators, `make_target`
- [[triage-evaluation]] — `assess_case`
- [[answers-nodes]] — `propose_and_check` · [[tracker-nodes]] — `sort_texts`
- [[Evaluation runs folder]] · [[samples-folder]]
- [[Test suite#test_evals.py]]

## Concepts
- [[LangSmith evaluations]] · [[False-answer rate]] · [[Saturated eval set]] · [[LLM-as-judge]]

## Related ADRs
- [[ADR-007-tracing]] · [[ADR-014-rules-first-llm-facts]] · [[ADR-022-facts-and-sensitive-answers]] · [[ADR-037-tracker-rules-batched-llm-code-match]]

## Related
- [[Decisions MOC]]
- [[Ch17-evaluating-llm-systems]]
- [[Runbook - evaluations]]
- [[CLI reference#jobhunt eval]]
