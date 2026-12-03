---
type: module
tags: [jobhunt/module, jobhunt/evals]
source: src/jobhunt/evals/harness.py
milestone: M10
aliases: [evals/harness.py, jobhunt.evals.harness, run_suite]
---

# evals/harness.py

> **Runs an evaluation suite with LangSmith's `aevaluate`, locally by default or as a LangSmith experiment, saves the report, and lists the cases that flipped since the last run.**

## Purpose

One loop for every suite in [[evals-suites]]. `aevaluate(target, data, evaluators, summary_evaluators)` runs the target on each example (in parallel, optionally several times), scores each output against its reference, then computes summary scores. With `upload_results=False` nothing leaves the machine and no API key is needed. The same code is therefore a local check after a prompt change and, with `--langsmith`, an experiment you can compare in the LangSmith UI. Each run is saved to the [[Evaluation runs folder]] and compared with the previous one.

## Where it sits

- **Called by:** [[cli]] `jobhunt eval` ([[CLI reference#jobhunt eval]]).
- **Calls:** [[evals-suites]] (`SUITES`, `make_target`), [[core-budget]] (cost of the run), [[core-models]] (model names), [[core-tracing]] (`make_client`, LangSmith mode only), the prompt versions in [[triage-prompts]], [[answers-prompts]] and [[tracker-prompts]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `NAMESPACE` | const | fixed UUID, so example ids are stable (`uuid5`) |
| `EvalSetupError` | exception | unknown suite, or `--langsmith` without `LANGSMITH_API_KEY` |
| `load_cases(samples, suite)` | function | JSONL cases from `samples/` |
| `to_examples(suite, cases)` | function | `langsmith.schemas.Example` objects without a dataset (local mode) |
| `versions(suite, services, batch_size)` | function | prompt version, models per role, fit thresholds or mail batch size, saved with the results |
| `sync_dataset(client, name, suite, cases)` | function | create `jobhunt-<suite>` or add the cases it lacks |
| `_summary` / `_primary` | helpers | summary scores plus error count; the first evaluator is the main score |
| `compare(previous, report)` | function | cases whose main score changed |
| `last_report(folder)` | function | newest saved JSON |
| `run_suite(services, name, langsmith, batch_size, repetitions, concurrency=4)` | async function | the whole run; returns the report with its path |

## How it works

```mermaid
flowchart TD
    A[load_cases] --> B[make_target]
    B --> C{langsmith?}
    C -- no --> D[to_examples + aevaluate upload_results=False, tracing off]
    C -- yes --> E[make_client + sync_dataset + aevaluate experiment]
    D & E --> F[rows: case, outputs, error, scores]
    F --> G[summary + cost + versions]
    G --> H[compare with last report]
    H --> I[state/evals/suite/stamp.json]
```

## Design decisions

- [[ADR-041-evaluations]] — code evaluators, local-first, saved reports, flipped cases.
- [[ADR-007-tracing]] — the LangSmith client keeps its anonymizer, though every case is fictional.

## Concepts used

[[LangSmith evaluations]] · [[Prompt version]] · [[False-answer rate]] · [[Saturated eval set]] · [[LLM budget]]

## Libraries

[[lib-langsmith]] · [[lib-python-stdlib]] (`uuid`, `json`, `warnings`)

## Config and data

Cases in the [[samples-folder]] (fictional); reports in the [[Evaluation runs folder]]; `[tracker] batch_size` and `[triage.llm]` thresholds in [[config-settings]]; `LANGSMITH_API_KEY` in the [[env-file]].

## Tests

[[Test suite#test_evals.py]] (local run with fake models, nothing uploaded, report and flipped cases).

## Gotchas

- `# LEARN:` `upload_results=False` keeps the **target's** runs local, but LangSmith still traced every **evaluator** call until `disable_evaluator_tracing=True` was added. The first test run showed 401s from the LangSmith API.
- `# LEARN:` the target ran in a "local" tracing mode that LangChain's tracer reads as "on", so model calls inside it were uploaded too. The target is now wrapped in `tracing_context(enabled=False)`.
- A beta warning about `upload_runs` is filtered in local mode.
- The cost is the change in the day's spend during the run, so a concurrent run would inflate it.

## Related

- [[evals-suites]]
- [[pkg-evals]]
- [[Runbook - evaluations]]
- [[Ch17-evaluating-llm-systems]]
- [[LangSmith evaluations]]
- [[Evaluation runs folder]]
