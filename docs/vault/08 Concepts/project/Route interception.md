---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/testing]
source: tests/browser_fakes.py, tests/naukri_site.py, tests/fixtures/
milestone: M6a
aliases: [page.route, FixtureBrowser, fixture pages, fake site]
---
# Route interception

> **In one sentence:** Playwright's `page.route("**/*", handler)` lets a test answer every request a page makes, so real browser code runs unchanged against local HTML that cannot change under it.

## Why it matters here
Form fillers must be tested with real clicks, typing and read-back — but never against a live site that might accept a submit.

## How jobhunt uses it
- `FixtureBrowser` in `tests/browser_fakes.py` runs a **real headless Chrome** and serves `tests/fixtures/*.html` (`greenhouse_form.html`, `portal_form.html`, `portal_hidden.html`, `naukri_*.html`) for real ATS URLs ([[Test fakes and fixtures]]).
- It is injected through `services.browser` like the real `BrowserProvider` ([[Dependency injection]]).
- `tests/naukri_site.py` answers like Naukri and remembers applications (a job shows "Applied" only after its last answer).
- Fixtures are deliberately unkind: a lookalike city listed first, late suggestions, a value that drops after typing, a disappearing file input; a submit button only sets `window.__submitted`.

## The shape
```python
async def answer(route):
    ...  # a URL containing a fixture key gets that file's HTML
await page.route("**/*", answer)
```

## Gotchas
- Real Chrome is slow (~5 s per test): upload pauses are patched out and Chrome availability is checked once per session.
- A fixture's stand-in for react-select kept a hidden required input and blocked its own submit — real react-select does not.

## Learn more
[[Ch12-browser-nodes]] · [[Test suite#test_greenhouse_form.py]] · [[Test suite#test_portal_form.py]]

## Related
[[Test fakes and fixtures]] · [[Read-back]] · [[Launch vs attach]] · [[lib-playwright]] · [[Test suite]]
