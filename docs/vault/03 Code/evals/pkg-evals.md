---
type: package
tags: [jobhunt/package, jobhunt/evals]
source: src/jobhunt/evals/
milestone: M10
aliases: [evals, jobhunt.evals, evaluations package]
---

# evals/

> **Offline and LangSmith evaluations of the three LLM steps (triage fit, answer proposals, mail sorting), on fictional cases, scored by code.**

## Place in the system

`evals` sits beside the pipeline, not in it. It is called only by `jobhunt eval` in [[cli]]. Its targets reuse the production functions from the triage, answers and tracker packages, so the evaluation measures the code that runs. Results go to the [[Evaluation runs folder]] and, with `--langsmith`, to a LangSmith experiment. See [[Ch17-evaluating-llm-systems]] for the reasoning.

## Modules

| Module | Role |
|---|---|
| [[evals-harness]] | `run_suite`: `aevaluate` locally or in LangSmith, saved report, flipped cases |
| [[evals-suites]] | the fit / answers / mail suites, code evaluators and production targets |
| `__init__.py` | docstring only |

## Dependencies between modules

```mermaid
flowchart TD
    cli[cli: jobhunt eval] --> harness[evals/harness.py]
    harness --> suites[evals/suites.py]
    harness --> tracing[core/tracing.py]
    harness --> prompts[triage/answers/tracker prompts]
    suites --> te[triage/evaluation.py]
    suites --> an[answers/nodes.py + resolvers.py]
    suites --> tn[tracker/nodes.py + prompts.py]
    suites --> pii[core/pii.py]
```

## Design decisions

[[ADR-041-evaluations]] · [[ADR-007-tracing]]

## Tests

[[Test suite#test_evals.py]] · [[Live tests]]

## Related

- [[Runbook - evaluations]]
- [[LangSmith evaluations]]
- [[Ch17-evaluating-llm-systems]]
- [[Evaluation runs folder]]
- [[Code MOC]]
- [[lib-langsmith]]
