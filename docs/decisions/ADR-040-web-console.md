# ADR-040: A local web console over the same driver, safe to leave running

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M9

## Context
Every pause (review, questions, approval, hand-off, "did it go through?") is
answered from the CLI. A daily run will leave several waiting each morning;
reading packets (résumé changes, answers, a form screenshot) is easier in a
browser. The plan named FastAPI + HTMX, and LangGraph ships its own server
(the Agent Server behind `langgraph dev`).

A page that can approve a live application is a target: any website can make
your browser send requests to 127.0.0.1.

## Options considered
1. **LangGraph's Agent Server** (threads, runs, interrupts over HTTP). Great for
   multi-user deployments; here the decisions must pass the driver's rules and
   domain tables (leases, attempts, "a live approval needs two acts"), and a
   generic thread API would bypass them.
2. **FastAPI + HTMX** (the plan). HTMX loads from a CDN or a vendored file.
3. **FastAPI + Jinja2, plain forms**, calling `apply/driver.py`; a few lines
   of script only for the tracker's live log (SSE).

## Decision
Option 3, `jobhunt console` (`web/app.py`), deviating from the plan's HTMX:
plain forms and redirects are enough for one user, and need no script from
elsewhere.
- **Same functions as the CLI** (`driver.decide`, `answer_questions`,
  `answer_handoff`, `answer_sent`, `continue_`), run as background tasks after
  the redirect; the page reads the applications row and `aget_state` and
  refreshes while the lease is held.
- **Busy thread** (the daily run holds its lease): the decision is queued in
  `resume_requests` (migration 7) and applied by the run's `requests` step;
  a **live approval is never queued** (`driver.LiveNeedsYou`), you retry.
- **Live submit**: tick "send it" AND type the company name (the CLI's two acts);
  the `[submit]` switch and every M6b gate still apply.
- **Safety**: 127.0.0.1 only and other `Host`s refused (DNS rebinding); a
  per-process token in every form and foreign `Origin`s refused (CSRF);
  Jinja2 autoescape (titles and subjects are untrusted); files from
  `state/artifacts` only; no API docs routes.
- The tracker runs from a button, streamed as Server-Sent Events from `graph.astream`.
- Dependencies: `jinja2`, `python-multipart` (FastAPI and uvicorn were added in M0).

## Consequences
- Every waiting decision can be made in a browser; the CLI keeps working the same way.
- One process per user; the token changes on restart (reload the page).
- Multi-user use would need authentication and the Agent Server or an API in front of the driver.

## Links
- `src/jobhunt/web/app.py`, `src/jobhunt/web/templates/`, `src/jobhunt/apply/driver.py` (`apply_request`)
- `tests/test_console.py`, `docs/learn/16-serving-graphs.md`
- https://docs.langchain.com/langgraph-platform
- ADR-019 (leases), ADR-020 (approval binding), ADR-030, ADR-039
