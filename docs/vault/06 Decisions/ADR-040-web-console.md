---
type: adr
tags: [jobhunt/adr, jobhunt/serving, jobhunt/console]
source: docs/decisions/ADR-040-web-console.md
milestone: M9
aliases: [ADR-040, "ADR 040", Web console decision]
---

# ADR-040: A local web console over the same driver, safe to leave running

> **`jobhunt console` is FastAPI + Jinja2 with plain forms, calling the same driver functions as the CLI as background tasks; decisions queued when the run holds the lease (never a live approval); 127.0.0.1 only, Host check, form token, autoescape.**

## Status
Accepted · **M9** · 2026-11-30 (refined by [[ADR-044-console-redesign]])

## Context
- Every pause is answered from the CLI; a daily run leaves several waiting each morning, and reading packets is easier in a browser.
- The plan named FastAPI + HTMX; LangGraph ships its own Agent Server.
- A page that can approve a live application is a target: any website can make your browser send requests to 127.0.0.1.

## Decision
- **Option 3**, deviating from the plan's HTMX: plain forms and redirects suffice for one user and need no outside script.
- **Same functions as the CLI** (`driver.decide`, `answer_questions`, `answer_handoff`, `answer_sent`, `continue_`) run as background tasks after the redirect; pages read the applications row and `aget_state` and refresh while the lease is held.
- **Busy thread:** the decision is queued in `resume_requests` (migration 7) and applied by the run's `requests` step; a **live approval is never queued** (`LiveNeedsYou`).
- **Live submit:** tick "send it" AND type the company name; the `[submit]` switch and every M6b gate still apply.
- **Safety:** 127.0.0.1 only, other `Host`s refused (DNS rebinding); a per-process token in every form and foreign `Origin`s refused (CSRF); Jinja2 autoescape; files from `state/artifacts` only; no API docs routes.
- The tracker runs from a button, streamed as Server-Sent Events from `graph.astream`.

## Alternatives considered
| Option | Verdict |
|---|---|
| LangGraph's Agent Server | a generic thread API would bypass the driver's rules (leases, attempts, two acts for live) |
| FastAPI + HTMX | HTMX from a CDN or a vendored file |
| **FastAPI + Jinja2, plain forms** (chosen) | no outside script; same driver |

## Consequences / trade-offs
- Every waiting decision can be made in a browser; the CLI works the same.
- One process per user; the token changes on restart.
- Multi-user use would need auth and the Agent Server or an API in front of the driver.

## Where in the code
- [[web-app]] — `local_only`, `checked_form`, `resume_later`, `/track/stream`
- [[web-templates]]
- [[apply-driver]] — `apply_request`, `LiveNeedsYou`
- [[table-resume_requests]]
- [[Test suite#test_console.py]]

## Concepts
- [[Resume requests queue]] · [[Leases]] · [[Agent Server and Studio]]
- [[Stream modes]] · [[Permission in context]]

## Related ADRs
- [[ADR-019-applications-table-leases]] · [[ADR-020-approval-binding]] · [[ADR-030-live-submit-protocol]] · [[ADR-039-daily-runner]] · [[ADR-044-console-redesign]]

## Related
- [[Decisions MOC]]
- [[Ch16-serving-graphs]]
- [[Web console]]
- [[Runbook - console]]
- [[lib-fastapi]]
