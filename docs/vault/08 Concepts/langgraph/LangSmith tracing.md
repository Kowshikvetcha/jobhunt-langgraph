---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/privacy]
source: src/jobhunt/core/tracing.py, src/jobhunt/core/env.py
milestone: M0
aliases: [tracing, traced(), anonymizer, JOBHUNT_TRACING, tracing_v2_enabled]
---
# LangSmith tracing

> **In one sentence:** a trace records every node and model call of a run in LangSmith; jobhunt only traces through a client whose **anonymizer** masks private values before anything is uploaded.

## Why it matters here
Traces are the best LLM debugging tool — and would upload your résumé and contact details. Automatic tracing (`LANGSMITH_TRACING`) uses an unmasked default client, so it is never used ([[ADR-007-tracing]]).

## How jobhunt uses it
- `core.tracing.traced(settings, tags=...)` ([[core-tracing]]): a no-op unless `JOBHUNT_TRACING=true` in `.env`; otherwise `tracing_v2_enabled(project_name=..., client=Client(anonymizer=...))`.
- `build_anonymizer` masks every value from [[data-private-values]] on every string of a run, using `core.pii.mask` ([[core-pii]]).
- Wraps `hello`, `discover`, `triage`, `track` and the daily run in [[cli]].
- `core/env.py` removes inherited `LANGSMITH_*` / `LANGCHAIN_*` variables ([[Env isolation]]).

## The shape
```python
with traced(services.settings, tags=["triage"]):
    async for chunk in graph.astream(inputs, context=..., stream_mode="updates"):
        ...
```

## Gotchas
- Studio runs are traced by the dev server, bypassing the anonymizer ([[Agent Server and Studio]]).
- Local evaluation runs trace nothing; a test fails if they touch the network ([[LangSmith evaluations]]).

## Learn more
[[Ch02-tooling]] · [[ADR-007-tracing]] · [[ADR-006-personal-data]]

## Related
[[Privacy model]] · [[Env isolation]] · [[Reversible masking]] · [[lib-langsmith]] · [[env-file]]
