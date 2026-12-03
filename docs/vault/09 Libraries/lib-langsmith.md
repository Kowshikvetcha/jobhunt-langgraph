---
type: library
tags: [jobhunt/library, jobhunt/observability]
source: pyproject.toml, uv.lock, src/jobhunt/core/tracing.py, src/jobhunt/evals/harness.py
milestone: M0
aliases: [langsmith, LangSmith]
---

# lib-langsmith

> **LangSmith's client: tracing goes through an anonymizer, and the evaluation harness (`aevaluate`) runs offline by default.**

## Version
- `langsmith>=0.4` (runtime); locked **0.16.2**. It is also a dependency of langchain-core.

## Why it was chosen
- [[ADR-007-tracing]]: the owner chose LangSmith for tracing, but only through a client that masks private values. `LANGSMITH_TRACING` is never used.
- [[ADR-041-evaluations]]: LangSmith's evaluator API, run locally (`upload_results=False`). It uploads only with `--langsmith`.

## Where it is used
| Module | APIs |
|---|---|
| [[core-tracing]] | `Client(anonymizer=create_anonymizer(replace))`, wrapped in langchain-core's `tracing_v2_enabled(project_name, client, tags)`. It is on only when `JOBHUNT_TRACING=true` |
| [[evals-harness]] | `langsmith.evaluation.aevaluate(target, data, evaluators, summary_evaluators, max_concurrency, num_repetitions, metadata)`, `schemas.Example` (uuid5 ids), `client.create_dataset` / `create_examples`, `tracing_context(enabled=False)` |

Commands: [[CLI reference#jobhunt eval]]. Keys: `LANGSMITH_API_KEY`, `JOBHUNT_TRACING` ([[env-file]]).

## Gotchas
- Automatic tracing (`LANGSMITH_TRACING`) uses a default client with no masking. [[Env isolation]] removes inherited copies of it.
- Studio runs are traced by the dev server, not through `traced()`. Use the fictional `samples/` data there.
- "Don't upload" still uploaded: `upload_results=False` still traced evaluator calls (`disable_evaluator_tracing=True` stopped that), and then the target was traced too. The local target now runs with tracing off ([[Ch17-evaluating-llm-systems]]).
- `test_evals.py` patches `requests.Session.request` so that a local run fails if it makes any network call.

## Tests
[[Test suite#test_pii.py]] (anonymizer masks nested payloads), [[Test suite#test_evals.py]].

## Related
- [[LangSmith tracing]]
- [[LangSmith evaluations]]
- [[Privacy model]]
- [[Evaluation runs folder]]
- [[data-private-values]]
- [[Runbook - evaluations]]
- [[lib-langgraph-cli]]
