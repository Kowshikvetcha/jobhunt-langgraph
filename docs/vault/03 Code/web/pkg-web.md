---
type: package
tags: [jobhunt/package, jobhunt/web, jobhunt/console]
source: src/jobhunt/web/
milestone: M9
aliases: [web, jobhunt.web, web package, console package]
---

# web/

> **The local web console: a FastAPI app, a view model, Jinja templates and static assets. A thin layer over the apply driver and the stores, on 127.0.0.1 only.**

## Place in the system

`web` is an **entry point**, like [[cli]] and [[runner]]. It owns no graph. It reads the stores in [[pkg-core]], resumes application threads through [[apply-driver]], and runs the tracker graph to stream its progress. The [[Daily run]] and the console can touch the same thread; [[Leases]] and the [[Resume requests queue]] keep them apart. See [[Web console]] for the user-facing tour.

## Modules

| Module | Role |
|---|---|
| [[web-app]] | `create_app()`: routes, local-only middleware, CSP, form token, background resumes, SSE tracker |
| [[web-view]] | view model: buckets, donut, funnel, meters, stepper, time formatting |
| [[web-templates]] | `base.html`, `_ui.html` macros and six page templates |
| [[web-static]] | `console.css`, `console.js`, `favicon.svg` |
| `__init__.py` | one-line docstring |

## Dependencies between modules

```mermaid
flowchart TD
    cli[cli: jobhunt console] --> app[web/app.py]
    app --> view[web/view.py]
    app --> tpl[templates]
    tpl --> static[static]
    app --> driver[apply/driver.py]
    app --> stores[core stores]
    app --> runner[runner.read_status]
    app --> tracker[tracker graph]
```

## Patterns

- **Nothing lives between requests.** The [[Checkpointer]] holds the thread; a page reads the pending interrupt with `aget_state`.
- **Long work after the redirect.** Resumes run as background tasks; the page refreshes while busy.
- **Defence in depth.** Host check (DNS rebinding), per-process form token and Origin check, autoescape, CSP `'self'`, files only under the artifacts folder.

## Design decisions

[[ADR-040-web-console]] · [[ADR-044-console-redesign]] · [[ADR-030-live-submit-protocol]] · [[ADR-020-approval-binding]]

## Tests

[[Test suite#test_console.py]] · [[Test suite#test_console_view.py]]

## Related

- [[Web console]]
- [[Code MOC]]
- [[Runbook - console]]
- [[Ch16-serving-graphs]]
- [[lib-fastapi]]
- [[System architecture]]
