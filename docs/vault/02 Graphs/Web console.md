---
type: graph
tags: [jobhunt/graph, jobhunt/web]
source: src/jobhunt/web/app.py, src/jobhunt/web/view.py, src/jobhunt/web/templates/
milestone: M9
aliases: [console, jobhunt console]
---

# Web console

> **A local FastAPI app on 127.0.0.1 where you take every decision: review, answer, approve or reject, confirm sends, start a job, link mail and watch progress. It drives the same application threads as the CLI.**

## Purpose

The CLI works, but deciding on many applications is easier with the packet, the screenshots and the form side by side. The console adds no new logic: it calls [[apply-driver]] and the tracker ([[ADR-040-web-console]], [[ADR-044-console-redesign]]).

## Pages

| Page | Shows |
|---|---|
| `/` Overview | counts, what needs you, last daily run |
| `/apps` Applications | applications by bucket |
| `/jobs` Not applied | qualified jobs without an attempt; Start button |
| `/app/{id}` | one application: packet, questions, approval form, history |
| `/progress` Progress & mail | job progress stages and mail, link form, Track button |
| `/run` Daily run | status and history of [[Daily run]] |
| `/artifacts/{path}` | résumé PDFs and screenshots from the artifacts folder |

## Actions (POST)

| Route | Does |
|---|---|
| `/app/{id}/decide` | approve/reject; live needs `send=on` **and** the company name typed → `allow_submit` |
| `/app/{id}/answer` | resumes the questions interrupt |
| `/app/{id}/done`, `/sent` | handoff and unconfirmed-send answers |
| `/app/{id}/continue` | resumes a stopped thread |
| `/job/start` | opens and runs a new attempt; refuses a job already sent |
| `/mail/{id}/link` | links a mail to a job |

GET `/track/stream` streams the tracker as Server-Sent Events (`stream_mode=["updates","custom"]`, [[Stream modes]]).

## Concurrency

Work runs as background tasks (`resume_later`). If a thread is leased elsewhere (`Busy`) the request is queued for the daily run, except live approvals, continue and start, which report busy instead ([[Resume requests queue]], [[Leases]]).

## Security

- `local_only` middleware: Host check, strict CSP, `Referrer-Policy: same-origin`, `nosniff` ([[Content Security Policy]]).
- `checked_form`: CSRF token plus `Origin` check on every POST. (`no-referrer` broke this — Chrome sent `Origin: null`.)
- Bound to 127.0.0.1, no reload.

## How it is run

`jobhunt console [--port 8765] [--open]` ([[CLI reference#jobhunt console]], [[Runbook - console]]).

## ADRs, chapters, tests

[[ADR-040-web-console]] · [[ADR-044-console-redesign]] — [[Ch16-serving-graphs]] — [[Test suite#test_console.py]] · [[Test suite#test_console_view.py]]

## Related

- [[pkg-web]]
- [[web-app]]
- [[web-view]]
- [[web-templates]]
- [[Application (graph)]]
- [[Graphs MOC]]
- [[lib-fastapi]]
