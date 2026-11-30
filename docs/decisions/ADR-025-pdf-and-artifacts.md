# ADR-025: Résumé PDFs from a separate headless Chrome; content-addressed artifacts; the file's hash in the approval

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M5

## Context
A tailored résumé must become a PDF that applicant-tracking systems parse
(real text, one column) and that you approve before it is uploaded. The old
pipeline shelled out to `chrome.exe --print-to-pdf`. M6 drives a logged-in
automation Chrome over CDP, which must not be disturbed by PDF work. Graph
nodes may run twice (retries, resumed crashes).

## Options considered
1. **Chrome subprocess** (`--print-to-pdf`), as before. Works, but a second way to drive a browser beside Playwright, and no control over margins or page count.
2. **A Python PDF library** (WeasyPrint, ReportLab). Extra native dependencies on Windows; different rendering from what a browser shows.
3. **Async Playwright, a separate headless browser** launched per résumé (`channel="chrome"`: your installed Chrome, nothing downloaded), closed after.

## Decision
Option 3 (validated by the M0 spike `win_playwright_cdp.py`).
- `render_pdf` prints A4 with explicit margins; if the normal layout spills onto another page, a compact layout is kept only when it saves a page (ported rule).
- `tailor.browser_channel = ""` switches to Playwright's own Chromium; `tailor.pdf = false` writes Markdown + HTML only. A PDF failure is reported in the packet (`pdf_error`), not raised.
- Files go to `state/artifacts/resumes/<job id>/<first 10 hex of the tailored Markdown's SHA-256>/First_Last_Company.{md,html,diff,pdf}`: re-running `render` rewrites the same folder.
- The packet carries the SHA-256 of the produced file (the PDF, or the Markdown without one); the approval is bound to the packet hash (ADR-020), so to that exact file.

## Consequences
- No lock and no shared profile with the automation Chrome; PDFs can render while a form is being filled.
- Chrome PDFs embed a creation date, so a re-render changes the PDF's hash: the packet always carries the hash of the file on disk when it was built. Two attempts with identical content share a folder; only one attempt per job can be open (ADR-019).
- `langgraph dev` may run on an event loop without subprocess support: there the PDF fails and is reported; Markdown and HTML are still written.

## Links
- https://playwright.dev/python/docs/api/class-page#page-pdf
- `src/jobhunt/tailor/render.py`, `src/jobhunt/tailor/nodes.py` (`render`)
- `scripts/spikes/win_playwright_cdp.py`, `tests/test_tailor_graph.py::test_pdf_with_a_real_headless_browser`
