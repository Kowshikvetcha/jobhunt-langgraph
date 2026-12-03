---
type: library
tags: [jobhunt/library, jobhunt/web]
source: pyproject.toml, uv.lock, src/jobhunt/web/app.py
milestone: M9
aliases: [python-multipart, multipart]
---

# lib-python-multipart

> **The form-body parser Starlette/FastAPI need for `await request.form()`. The console never imports it, but form posts fail without it.**

## Version
- `python-multipart>=0.0.20` (runtime); locked **0.0.34**. It was added with Jinja2 in M9 ([[ADR-040-web-console]]).

## Where it is used
- [[web-app]] `checked_form()`: every POST (approve/reject, answers, sent, done, continue, start a job) reads `await request.form()`, then checks the `csrf` field against the per-process token and the `Origin` header.
- The console posts URL-encoded forms. Nothing is uploaded through the console.

## Gotchas
- Starlette raises an error asking for python-multipart when `request.form()` runs without it installed, which is why it is declared although no module imports it.

## Related
- [[lib-fastapi]]
- [[lib-jinja2]]
- [[Web console]]
- [[Safety model]]
