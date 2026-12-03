---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/serving]
source: src/jobhunt/web/app.py, src/jobhunt/web/static/
milestone: M9
aliases: [CSP, local_only, CSRF token, DNS rebinding, Host check]
---
# Content Security Policy

> **In one sentence:** every console page is sent with a `Content-Security-Policy` that lets it load and run only the console's own files, so even a job title that slipped past escaping could not run script.

## Why it matters here
The console can send an application, and it shows text from the internet (job titles, mail subjects). Any website can also make your browser talk to 127.0.0.1 ([[ADR-044-console-redesign]], [[ADR-040-web-console]]).

## How jobhunt uses it
- `CSP` constant and the `local_only` HTTP middleware in [[web-app]]: refuses any Host but 127.0.0.1/localhost (DNS rebinding), adds CSP and `Referrer-Policy: same-origin` to HTML, `nosniff` to everything.
- `checked_form`: a per-process token in every form (compared with `secrets.compare_digest`) and a foreign `Origin` refused (CSRF).
- Jinja2 autoescape ([[web-templates]]); files served from `state/artifacts` only.
- No inline `<script>`, `style=""` or `onclick=`: one script and one stylesheet from `/static` ([[web-static]]); charts are server-side SVG attributes, which CSP allows ([[web-view]]).

## The shape
```python
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'none'")
```

## Gotchas
- `Referrer-Policy: no-referrer` made Chrome send `Origin: null` with form posts, which `checked_form` (rightly) refused — every button failed; `same-origin` fixed it.
- Adding an inline script to a template is blocked by the browser, and a test in `test_console_view.py` fails.

## Learn more
[[Ch16-serving-graphs]] · [[ADR-044-console-redesign]] · [[Test suite#test_console_view.py]]

## Related
[[Web console]] · [[Safety model]] · [[lib-fastapi]] · [[lib-jinja2]] · [[Runbook - console]]
