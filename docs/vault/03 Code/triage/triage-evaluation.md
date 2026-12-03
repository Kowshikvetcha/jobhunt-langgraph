---
type: module
tags: [jobhunt/module, jobhunt/triage, jobhunt/evals]
source: src/jobhunt/triage/evaluation.py
milestone: M2
aliases: [triage/evaluation.py, jobhunt.triage.evaluation, assess_case, eval-triage]
---
# triage-evaluation

> A small labelled evaluation of triage's LLM stage: ten fictional postings run through the same prompt, schema, score and thresholds as the graph, so a prompt, model or threshold change can be measured.

## Purpose
Guards prompt changes ([[ADR-014-rules-first-llm-facts]]): the four `PROMPT_VERSION`s were each caught
by this set. Since M10, `assess_case` is the target of the `fit` suite in the evaluation harness
([[ADR-041-evaluations]]).

## Where it sits
- `jobhunt eval-triage` ([[cli]]) calls `load_cases`, `sample_profile`, `evaluate`.
- [[evals-suites]] uses `sample_profile` (all suites) and `assess_case` (the `fit` target).
- Uses [[triage-prompts]] and [[triage-verdict]]; services `budget` ([[core-budget]]) and `models` ([[core-models]]).

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `EvalRow` | dataclass | `id`, `title`, `label`, `verdict`, `score`, `judged`; `correct` is true if label is `either` or equals the verdict |
| `load_cases(path)` | function | JSON lines → case dicts |
| `sample_profile(path)` | function | the fictional profile without template comments |
| `assess_case(services, profile, case)` | async function | trim JD → `fast` + `FitAssessment` → `fit_score` → `llm_outcome` → `judge` + `JudgeVerdict` if borderline; returns `{verdict, score, judged}` |
| `evaluate(services, cases, profile)` | async function | `assess_case` for each case, sequentially → `list[EvalRow]` |

## How it works
Labels are `qualified`, `skipped` or `either` (genuinely borderline). No graph and no cache: every run asks the models (the docstring says about $0.02; ADR-014 says ~$0.01). Budget tracking still applies.

## Design decisions
[[ADR-014-rules-first-llm-facts]] · [[ADR-041-evaluations]]

## Concepts used
[[LangSmith evaluations]] · [[LLM-as-judge]] · [[Prompt version]] · [[Saturated eval set]]

## Config and data
`samples/triage_eval.jsonl` and `samples/profile.example.md` ([[samples-folder]]); `[triage.llm]` thresholds.

## Tests
[[Test suite#test_live_triage_eval.py]] (live, opt-in, see [[Live tests]]) · [[Test suite#test_evals.py]]

## Gotchas
- All postings and the profile are fictional, so the eval never sends personal data.
- Read real outputs too (`jobhunt show`), not only accuracy ([[Ch05-llm-nodes]]).

## Related
[[triage-prompts]] · [[triage-verdict]] · [[evals-suites]] · [[Runbook - evaluations]] · [[CLI reference#jobhunt eval-triage]] · [[Ch17-evaluating-llm-systems]]
