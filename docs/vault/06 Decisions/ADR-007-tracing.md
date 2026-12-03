---
type: adr
tags: [jobhunt/adr, jobhunt/foundations, jobhunt/privacy]
source: docs/decisions/ADR-007-tracing.md
milestone: M0
aliases: [ADR-007, "ADR 007", Tracing decision]
---

# ADR-007: LangSmith tracing, only through an anonymizer

> **`LANGSMITH_TRACING` is never used; `JOBHUNT_TRACING=true` makes `core.tracing.traced()` trace a run through a `langsmith.Client` whose anonymizer masks private values and e-mail addresses.**

## Status
Accepted · **M0** · 2026-11-29

## Context
- Tracing is the main debugging tool for LLM apps; the owner chose LangSmith (cloud).
- Traces hold prompts and outputs — here résumé text, profile facts, salary answers, contacts — uploaded to a third party.

## Decision
- **Option 2:** explicit tracing with an anonymizing client, `tracing_v2_enabled(client=Client(anonymizer=...))` around each run.
- Env isolation ([[ADR-004-own-environment]]) removes any inherited `LANGSMITH_TRACING`.
- The anonymizer (built with LangSmith's `create_anonymizer`) masks every value in `data/private_values.txt` and every e-mail address.
- From M1, graph state carries ids and paths instead of JD text or page HTML, which also keeps traces small.

## Alternatives considered
| Option | Verdict |
|---|---|
| `LANGSMITH_TRACING=true` (documented default) | zero code, but a default client with no masking |
| **Explicit tracing with an anonymizer** (chosen) | opt-in, masked |
| Self-hosted Langfuse / no tracing | rejected by the owner in favour of LangSmith |

## Consequences / trade-offs
- Only listed values and e-mails are masked; free-text facts can still appear. Tracing is **off by default**.
- Studio runs are traced by the dev server, not through `traced()` — use synthetic `samples/` data there.
- Verified offline by `test_anonymizer_masks_nested_trace_payloads`; a live trace should be inspected once after enabling.

## Where in the code
- [[core-tracing]] — `traced()`, the anonymizer
- [[core-pii]] — the private values it masks
- [[core-env]] — strips inherited tracing variables
- [[env-file]] — `JOBHUNT_TRACING`
- [[Test suite#test_pii.py]]

## Concepts
- [[LangSmith tracing]] — what a trace holds
- [[Env isolation]] — why the default switch cannot leak in
- [[Agent Server and Studio]] — the one path that bypasses `traced()`

## Related ADRs
- [[ADR-006-personal-data]] — the private-values list
- [[ADR-011-postings-out-of-state]] — small state, small traces
- [[ADR-038-mail-privacy]] — mail never enters state or traces
- [[ADR-041-evaluations]] — eval uploads carry the same anonymizer

## Related
- [[Decisions MOC]]
- [[Ch02-tooling]]
- [[Privacy model]]
- [[lib-langsmith]]
- [[Runbook - Studio and debugging]]
