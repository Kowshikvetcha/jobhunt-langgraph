---
type: library
tags: [jobhunt/library, jobhunt/web]
source: pyproject.toml, uv.lock, src/jobhunt/web/templates/
milestone: M9
aliases: [jinja2, Jinja, Jinja2Templates]
---

# lib-jinja2

> **The template engine for the console's HTML pages. It escapes by default, which matters because job titles and mail subjects are untrusted text.**

## Version
- `jinja2>=3.1` (runtime); locked **3.1.6**. Added in M9.

## Why
- [[ADR-040-web-console]]: server-rendered pages with plain forms. Autoescape is one of the console's safety layers, with a CSP behind it ([[ADR-044-console-redesign]]).

## Where it is used
- [[web-app]] creates `Jinja2Templates(directory=.../templates)` and registers the filters `artifact` and `when` and the globals `asset_v` and `BUCKETS`. It renders with `TemplateResponse(request, name, ctx)`.
- [[web-templates]]: `base.html` is extended by `home`, `jobs`, `apps`, `app`, `progress` and `run`. `_ui.html` holds the macros (`icon`, `chip`, `bar`, `fit`, `status`, `apply_form`, `flash`, ...), imported as `ui`.
- No template uses `|safe`.

## Gotchas
- Jinja2 is never imported by name: FastAPI's `fastapi.templating` wraps it.
- Every form template must include the CSRF token field, or the post is refused.

## Related
- [[lib-fastapi]]
- [[web-templates]]
- [[web-view]]
- [[Content Security Policy]]
- [[Web console]]
