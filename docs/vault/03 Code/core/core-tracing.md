---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/privacy, jobhunt/observability]
source: src/jobhunt/core/tracing.py
milestone: M0
aliases: [core/tracing.py, jobhunt.core.tracing, traced, make_client]
---

# core/tracing.py

> **LangSmith tracing that always goes through an anonymizer: on only when `JOBHUNT_TRACING` is true, and only with a client that masks private values.**

## Purpose

LangChain and LangGraph trace automatically when `LANGSMITH_TRACING=true` is in the environment, but that path uses a default client with no masking. jobhunt never uses it. Instead, `traced()` turns tracing on explicitly with `tracing_v2_enabled(client=...)`, passing a `langsmith.Client` whose anonymizer replaces every private value in each run's inputs and outputs before upload.

## Where it sits

- **Used by:** [[cli]] (`hello`, `discover`, `triage`, `track`, `run`), [[evals-harness]] (`make_client` for LangSmith-mode evaluations).
- **Calls:** [[core-pii]] (`load_private_values`, `literal_patterns`, `mask`) and [[core-settings]] (`tracing_enabled`, `[tracing] project`, `paths.private_values`).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `build_anonymizer(values)` | function | `create_anonymizer` with a replacer that calls `mask` on every string node |
| `make_client(settings)` | function | `langsmith.Client(anonymizer=...)` built from [[data-private-values]] |
| `traced(settings, tags)` | context manager | `tracing_v2_enabled(project, client, tags)` when tracing is on; otherwise yields `None` |

## How it works

```mermaid
flowchart LR
    CLI[CLI command] --> T{settings.tracing_enabled?}
    T -- no --> N[run graph untraced]
    T -- yes --> C[make_client: Client + anonymizer]
    C --> W[tracing_v2_enabled project, client, tags]
    W --> G[run graph] --> U[LangSmith: masked inputs/outputs]
```

## Design decisions

- [[ADR-007-tracing]] — explicit, masked tracing only.
- [[ADR-006-personal-data]] — the same private-value list as the commit guard.
- [[ADR-004-own-environment]] — inherited `LANGSMITH_TRACING` is removed by [[core-env]].

## Concepts used

[[LangSmith tracing]] · [[Env isolation]] · [[Privacy model]]

## Libraries

[[lib-langsmith]] · [[lib-langchain]] (`langchain_core.tracers.context`)

## Config and data

`JOBHUNT_TRACING` and `LANGSMITH_API_KEY` in the [[env-file]]; `[tracing] project` in [[config-settings]]; [[data-private-values]].

## Tests

[[Test suite#test_pii.py]] (the anonymizer masks values) · [[Test suite#test_core.py]] (env isolation drops `LANGSMITH_TRACING`).

## Gotchas

- `# LEARN:` `LANGSMITH_TRACING` is deliberately left **unset**: setting it would start a second, unmasked tracing path. [[core-env]] removes inherited copies.
- Runs started from Studio (`langgraph dev`) are not wrapped by `traced()`; see [[Runbook - Studio and debugging]].

## Related

- [[LangSmith tracing]]
- [[core-pii]]
- [[core-env]]
- [[lib-langsmith]]
- [[Privacy model]]
- [[pkg-core]]
