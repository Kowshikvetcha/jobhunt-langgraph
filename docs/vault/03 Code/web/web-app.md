---
type: module
tags: [jobhunt/module, jobhunt/web, jobhunt/console]
source: src/jobhunt/web/app.py
milestone: M9
aliases: [web/app.py, jobhunt.web.app, create_app, console app]
---

# web/app.py

> **The FastAPI web console: every decision the CLI offers, in your browser on 127.0.0.1. A thin layer over the same driver functions, with resumes run as background tasks.**

## Purpose

`create_app()` builds the [[Web console]]. A page reads the [[table-applications]] row (what waits) and the thread's pending interrupt (what it waits **with**). A button resumes the thread through [[apply-driver]] with `Command(resume=...)`. Nothing about a thread lives in this process between requests: the [[Checkpointer]] holds it. The app also streams the tracker's progress as Server-Sent Events and serves files from the [[Artifacts folder]].

## Where it sits

- **Started by:** [[cli]] `jobhunt console` (uvicorn on 127.0.0.1:8765); see [[CLI reference#jobhunt console]].
- **Calls:** [[apply-driver]] (`open_graph`, `decide`, `continue_`, `run_attempt`, `apply_request`, `open_attempt`, `thread_config`), [[core-applications]], [[core-mail-store]], [[runner]] (`read_status`), [[tracker-rules]] (`STAGE`), the tracker builder from [[tracker-graph]], and [[web-view]] for every number on the dashboard.
- **Renders:** [[web-templates]] with [[web-static]] assets.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `HERE`, `LOCAL_HOSTS`, `ARTIFACT_PREFIX` | consts | package folder; `127.0.0.1`, `localhost`; `state/artifacts/` |
| `CSP` | const | `'self'` only for scripts, styles, images (+`data:`), connections, fonts; no objects, frames or foreign form targets |
| `asset_version()` | function | first 10 hex characters of a sha256 over `console.css` + `console.js`, used as `?v=` |
| `artifact_url(path)` | function | `state/artifacts/...` → `/artifacts/...` (Jinja filter `artifact`) |
| `create_app(services, extra_hosts)` | function | builds the app; no `/docs`; a per-process form token |
| `local_only` | middleware | 400 for any other Host; adds CSP and `Referrer-Policy: same-origin` to HTML; `nosniff` on all |
| `checked_form` | helper | constant-time token check plus an Origin check |
| `resume_later` / `_resume` | helpers | run the resume after the redirect; turn `Busy` into a queued request or a flash |
| `schedule` | helper | marks the app as `running` and adds a background task |

### Routes

| Route | What it does |
|---|---|
| `GET /` | dashboard: overview, waiting, stuck, recent, queued, sent, next up |
| `GET /apps` | every attempt with its bucket and counts |
| `GET /jobs` | jobs triage kept and not applied to |
| `GET /app/{id}` | one attempt: row, interrupt payload (`aget_state`), busy/working, steps, job status, queued requests |
| `GET /progress` | jobs by mail stage, unmatched and recent mail |
| `GET /run` | last run status and the last 20 history lines |
| `GET /artifacts/{path}` | a file, only inside the artifacts folder |
| `POST /app/{id}/decide` | approve / reject; a live approval needs "send it" ticked **and** the company typed |
| `POST /app/{id}/answer` | `q:<key>` fields → answers; `abandon` → reject |
| `POST /app/{id}/done` | hand-off result: `applied` / `skipped` |
| `POST /app/{id}/sent` | your answer to "did it go through?": `confirmed` / `not_sent` |
| `POST /job/start` | new attempt (live or dry run) run to its first pause; refuses a sent job |
| `POST /app/{id}/continue` | resume a stuck attempt |
| `POST /mail/{id}/link` | tie unmatched mail to a job and advance its progress |
| `GET /track/stream` | runs the tracker and streams `updates` + `custom` events as SSE, ending with `event: end` |

## How it works

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant T as background task
    participant D as apply driver
    B->>A: POST /app/7/decide (token)
    A->>A: checked_form, live checks
    A-->>B: 303 /app/7 "Working on it..."
    A->>T: resume_later
    T->>D: decide (take lease, Command resume)
    alt lease held elsewhere
        T->>T: queue_request (not for live / continue / start)
    end
    B->>A: GET /app/7 (refreshes while busy)
```

## Design decisions

- [[ADR-040-web-console]] — localhost only, form token, background resumes, queued decisions.
- [[ADR-044-console-redesign]] — static CSS/JS, CSP, view model.
- [[ADR-030-live-submit-protocol]] — a live approval is never queued and needs two acts.
- [[ADR-020-approval-binding]] — the form posts the `packet_hash` it showed.

## Concepts used

[[Content Security Policy]] · [[Command resume]] · [[Interrupts]] · [[Leases]] · [[Resume requests queue]] · [[Stream modes]] · [[Custom stream]] · [[Approval packet hash]] · [[Dry run vs live]]

## Libraries

[[lib-fastapi]] · [[lib-jinja2]] · [[lib-python-multipart]] · [[lib-uvicorn]] · [[lib-langgraph]]

## Config and data

`[submit] enabled`, `[caps]`, `[tracker] max_concurrency`, `paths.artifacts`, `paths.run_history` in [[config-settings]]; reads [[Run status files]].

## Tests

[[Test suite#test_console.py]] (host check, token, routes, queueing, live gate) · [[Test suite#test_console_view.py]] (view model, no inline script or style).

## Gotchas

- `# LEARN:` CSP: even if an escaping bug let a job title inject `<script>`, the browser would not run it.
- `# LEARN:` any website can make your browser send requests to 127.0.0.1. The Host check stops DNS rebinding; the form token stops a foreign page posting a decision.
- `# LEARN:` `Referrer-Policy: same-origin`, not `no-referrer`. Under `no-referrer` Chrome sent `Origin: null` with form posts, `checked_form` refused them, and every button failed.
- `# LEARN:` SSE is a response that stays open and sends `data:` lines; the page's `EventSource` receives each one.
- The `running` set marks an app as working from your click on, because the redirect usually arrives before the background task has taken the lease.

## Related

- [[Web console]]
- [[web-view]]
- [[web-templates]]
- [[apply-driver]]
- [[Runbook - console]]
- [[Ch16-serving-graphs]]
- [[pkg-web]]
