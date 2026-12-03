---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/evaluation]
source: src/jobhunt/evals/harness.py, src/jobhunt/evals/suites.py
milestone: M10
aliases: [aevaluate, dataset, experiment, evaluator, summary evaluator, target]
---
# LangSmith evaluations

> **In one sentence:** `langsmith.aevaluate(target, data, evaluators, summary_evaluators, ...)` runs a target over labelled examples and scores each run and the whole experiment — locally with `upload_results=False`, or as a LangSmith experiment.

## Why it matters here
Three steps make LLM judgments (fit, answer proposals, mail sorting). A prompt, threshold or model change needs a fixed labelled set, scored the same way, compared with last time ([[ADR-041-evaluations]]).

## How jobhunt uses it
- [[evals-harness]] `run_suite(...)`: local by default; `--langsmith` runs `sync_dataset` (`jobhunt-<suite>`, adds only new cases) and a named experiment. Each run is saved under `state/evals/<suite>/` and `compare` lists flipped cases ([[Evaluation runs folder]]).
- [[evals-suites]]: targets are the **production** functions — `assess_case` (fit), `propose_and_check` (answers), `sort_texts` (mail); code evaluators `verdict_ok`, `answer_correct`, `false_answer`, `category_ok`, `company_ok`, `quote_checked`.
- Cases are fictional, in [[samples-folder]].

## The shape
```python
res = await aevaluate(offline, data=to_examples(suite, cases),
                      evaluators=..., summary_evaluators=...,
                      max_concurrency=concurrency, num_repetitions=repetitions,
                      upload_results=False, disable_evaluator_tracing=True)
```

## Gotchas
- "Don't upload" still traced evaluator calls until `disable_evaluator_tracing=True`, and target calls until the local target ran with tracing off (`test_a_local_run_never_reaches_the_network`).
- `--repeat` must re-run the target, not reuse one batch answer.

## Learn more
[[Ch17-evaluating-llm-systems]] · [[Runbook - evaluations]] · [[Test suite#test_evals.py]] · [[CLI reference#jobhunt eval]]

## Related
[[False-answer rate]] · [[Saturated eval set]] · [[LLM-as-judge]] · [[lib-langsmith]]
