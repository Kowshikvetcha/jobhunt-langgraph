---
type: library
tags: [jobhunt/library, jobhunt/web]
source: pyproject.toml, uv.lock, src/jobhunt/cli.py
milestone: M9
aliases: [uvicorn]
---

# lib-uvicorn

> **The ASGI server that runs the console in-process: `uvicorn.run(create_app(services), host="127.0.0.1", port=p)`.**

## Version
- `uvicorn>=0.34` (runtime); locked **0.55.0**. Added at M0 for the spike.

## Why
- [[ADR-005-async-first]]: the M0 spike `win_uvicorn_playwright.py` showed that uvicorn started programmatically **without reload** keeps the Proactor loop, so a request can launch Playwright ([[Spikes]]).
- [[ADR-040-web-console]]: one process per user, bound to 127.0.0.1.

## Where it is used
- [[cli]] `console` command ([[CLI reference#jobhunt console]]): `--port` (default `[console] port`), `--open` opens the browser, and `log_level="warning"`.

## Gotchas
- Never use `--reload` or multiple workers. Those modes have switched Windows to the Selector loop in the past, and browser work would then fail.
- The CSRF token changes on every restart, so reload the page.

## Related
- [[lib-fastapi]]
- [[web-app]]
- [[Web console]]
- [[Runbook - console]]
