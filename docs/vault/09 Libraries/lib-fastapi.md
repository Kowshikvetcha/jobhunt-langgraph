---
type: library
tags: [jobhunt/library, jobhunt/web]
source: pyproject.toml, uv.lock, src/jobhunt/web/app.py
milestone: M9
aliases: [fastapi, FastAPI, starlette]
---

# lib-fastapi

> **The web framework behind `jobhunt console`: a local app with plain forms, redirects, background tasks and one Server-Sent Events stream.**

## Version
- `fastapi>=0.115` (runtime); locked **0.165.0**. It brings `starlette` (1.10.0). Added at M0 for the spike and used from M9.

## Why it was chosen
- [[ADR-040-web-console]]: FastAPI + Jinja2 + plain forms, not HTMX and not LangGraph's Agent Server. The console calls the same `driver` functions as the CLI.
- [[ADR-044-console-redesign]]: its own CSS/JS, locked down by a CSP.

## Where it is used
- [[web-app]]: `FastAPI(docs_url=None, redoc_url=None, openapi_url=None)`, `Jinja2Templates`, `StaticFiles` mounted at `/static`, `@app.middleware("http")` (local hosts only, CSP and `nosniff` headers), `await request.form()` with a per-process CSRF token (`secrets.compare_digest`), `RedirectResponse(303)`, `FileResponse` for artifacts only, `BackgroundTasks` for resuming threads, and a `StreamingResponse` SSE feed from `graph.astream`.
- [[Test suite#test_console.py]] uses `fastapi.testclient.TestClient`.

## Gotchas
- `TestClient` runs background tasks before it returns, but a real browser's redirect arrives first. The console marks an application "working" at the click ([[Ch16-serving-graphs]]).
- Other `Host`s are refused (DNS rebinding) and so are foreign `Origin`s (CSRF).

## Related
- [[Web console]]
- [[lib-uvicorn]]
- [[lib-jinja2]]
- [[lib-python-multipart]]
- [[Content Security Policy]]
- [[Runbook - console]]
