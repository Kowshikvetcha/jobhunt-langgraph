---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook, jobhunt/evals]
source: src/jobhunt/evals/, samples/evals/
milestone: M10
aliases: [Evals, Run evaluations]
---

# Runbook - evaluations

> **Measure the LLM steps on labelled cases before and after any prompt or model change.**

## Steps

1. `jobhunt eval` — runs all suites: `fit` (triage facts + verdict), `answers` (proposals and judge), `mail` (tracker labels).
2. One suite: `jobhunt eval fit`. Noise check: `--repeat 3`.
3. Cheaper bulk run: `--batch`. Upload to LangSmith: `--langsmith` (needs `LANGSMITH_API_KEY`).
4. Read the report: accuracy per case and, for answers, the false-answer rate — an invented answer counts worse than a question left for you ([[False-answer rate]]).
5. Results are kept under the evaluation runs folder ([[Evaluation runs folder]]).

## When to run

| Change | Suite |
|---|---|
| triage prompt (bump `PROMPT_VERSION`) | fit |
| a model in `models.toml` | all |
| answers prompts / `bank_min_score` | answers |
| tracker prompt or rules | mail |

## Safety notes

- Cases are fictional; never add real mail or real company names.
- 100 % means the set is saturated, not that the step is perfect — add harder cases ([[Saturated eval set]]).
- Evals spend real LLM money under the daily budget.

## Related

- [[evals-harness]]
- [[evals-suites]]
- [[CLI reference#jobhunt eval]]
- [[Ch17-evaluating-llm-systems]]
- [[ADR-041-evaluations]]
- [[LangSmith evaluations]]
- [[Operations MOC]]
