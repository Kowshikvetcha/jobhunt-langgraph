# ADR-007: LangSmith tracing, only through an anonymizer

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0

## Context
Tracing is the main debugging tool for LLM applications. The owner chose
LangSmith (cloud). Traces contain prompts and outputs — here that means résumé
text, profile facts, salary answers and contact details, uploaded to a third party.

## Options considered
1. **`LANGSMITH_TRACING=true`** (the documented default) — zero code, but uses a
   default client with no masking.
2. **Explicit tracing with an anonymizing client** — `tracing_v2_enabled(client=Client(anonymizer=...))` around each run.
3. **Self-hosted Langfuse / no tracing** — rejected by the owner in favour of LangSmith.

## Decision
Option 2. `LANGSMITH_TRACING` is never used (env isolation removes inherited
copies). `JOBHUNT_TRACING=true` in `.env` makes `core.tracing.traced()` trace a
run through a `langsmith.Client` whose anonymizer (`create_anonymizer`) masks every
value in `data/private_values.txt` and every e-mail address. Graph state keeps
IDs and file paths rather than JD text or page HTML (from M1), which also keeps
traces small.

## Consequences
- Only values listed in `private_values.txt` (and e-mails) are masked; free-text facts can still appear. Tracing is off by default.
- Studio runs are traced by the dev server, not through `traced()`: use synthetic `samples/` data there.
- Verified offline by `tests/test_pii.py::test_anonymizer_masks_nested_trace_payloads`; a live trace should be inspected once after enabling.

## Links
- https://docs.langchain.com/oss/python/langgraph/observability
- https://docs.langchain.com/langsmith/mask-inputs-outputs
- `src/jobhunt/core/tracing.py`
