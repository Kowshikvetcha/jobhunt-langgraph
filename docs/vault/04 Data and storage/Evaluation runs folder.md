---
type: storage
tags: [jobhunt/storage, jobhunt/evals]
source: src/jobhunt/evals/harness.py
milestone: M10
aliases: [state/evals]
---

# Evaluation runs folder

> **`state/evals/<suite>/<time>.json` — every `jobhunt eval` run saved locally and compared with the previous one.**

## Who writes it

`run_suite()` in [[evals-harness]], for the suites in [[evals-suites]]:

| Suite | Cases (in [[samples-folder]]) | Measures |
|---|---|---|
| `fit` | `samples/triage_eval.jsonl` | the triage LLM stage (fit facts, verdict, judge) |
| `answers` | `samples/evals/answers.jsonl` | answers proposed from the profile and checked by the judge ([[False-answer rate]]) |
| `mail` | `samples/evals/mail.jsonl` | the tracker's mail sorting (batch call, quote check) |

## Report shape (one JSON file per run)

| Key | Meaning |
|---|---|
| `suite`, `started`, `finished` | identity and timing |
| `mode` | `local` (nothing leaves the machine) or `langsmith` (an experiment, needs `LANGSMITH_API_KEY`) |
| `experiment` | LangSmith experiment name (langsmith mode) |
| `repetitions`, `meta` | repetitions; what was measured: models per role, prompt version, thresholds |
| `cost_usd` | budget spent during the run (from [[table-llm_usage]]) |
| `primary`, `summary` | the headline metric and summary scores |
| `rows` | per case: inputs, reference, outputs, error, scores |
| `flipped` | cases whose primary score changed since the previous file in the folder |

File name = the start time with `:` and `-` removed. `last_report()` reads the newest file to compute `flipped`.

## Why keep them locally

The same code is a free local regression check after every prompt change and, with a key, a LangSmith
experiment ([[ADR-041-evaluations]]). The local file is the history even without LangSmith.
All cases are fictional, so the reports hold no personal data.

## Related

- [[evals-harness]]
- [[evals-suites]]
- [[LangSmith evaluations]]
- [[Runbook - evaluations]]
- [[ADR-041-evaluations]]
- [[Ch17-evaluating-llm-systems]]
- [[Storage MOC]]
