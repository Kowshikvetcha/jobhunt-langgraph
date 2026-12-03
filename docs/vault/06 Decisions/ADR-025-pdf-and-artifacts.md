---
type: adr
tags: [jobhunt/adr, jobhunt/tailor, jobhunt/storage]
source: docs/decisions/ADR-025-pdf-and-artifacts.md
milestone: M5
aliases: [ADR-025, "ADR 025", PDF and artifacts decision]
---

# ADR-025: Résumé PDFs from a separate headless Chrome; content-addressed artifacts; the file's hash in the approval

> **`render_pdf` uses async Playwright with a fresh headless browser per résumé (installed Chrome via `channel="chrome"`); files go to a folder named by the tailored Markdown's hash; the packet carries the produced file's SHA-256.**

## Status
Accepted · **M5** · 2026-11-30

## Context
- A tailored résumé must become a PDF that ATSs parse (real text, one column) and that you approve before upload.
- The old pipeline shelled out to `chrome.exe --print-to-pdf`. M6 drives a logged-in automation Chrome that PDF work must not disturb. Nodes may run twice.

## Decision
- **Option 3:** async Playwright, a separate headless browser launched per résumé and closed after (validated by the M0 spike `win_playwright_cdp.py`).
- A4 with explicit margins; if the normal layout spills onto another page, a compact layout is kept only when it saves a page (ported rule).
- `tailor.browser_channel = ""` → Playwright's own Chromium; `tailor.pdf = false` → Markdown + HTML only. A PDF failure is reported in the packet (`pdf_error`), not raised.
- Files: `state/artifacts/resumes/<job id>/<first 10 hex of the Markdown's SHA-256>/First_Last_Company.{md,html,diff,pdf}` — re-running `render` rewrites the same folder.
- The packet carries the SHA-256 of the produced file (PDF, or Markdown without one); the approval binds to the packet hash, hence to that exact file.

## Alternatives considered
| Option | Verdict |
|---|---|
| Chrome subprocess `--print-to-pdf` | a second way to drive a browser; no control over margins or page count |
| A Python PDF library (WeasyPrint, ReportLab) | native deps on Windows; renders differently from a browser |
| **Playwright, separate headless browser** (chosen) | one browser stack; no shared profile or lock with the automation Chrome |

## Consequences / trade-offs
- No lock and no shared profile with the automation Chrome: PDFs render while a form is being filled.
- Chrome embeds a creation date, so a re-render changes the PDF hash; the packet always carries the hash of the file on disk at build time.
- Under `langgraph dev` (no subprocess support on its loop) the PDF fails and is reported; Markdown and HTML still land.

## Where in the code
- [[tailor-render]] — Markdown → HTML → PDF, one-page fit
- [[tailor-nodes]] — `render`, `file_stem`
- [[Artifacts folder]]
- [[config-settings]] — `[tailor]` `pdf`, `browser_channel`
- [[Test suite#test_tailor_graph.py]] — `test_pdf_with_a_real_headless_browser`

## Concepts
- [[Content-addressed artifacts]] · [[Approval packet hash]]
- [[Launch vs attach]] — why the PDF browser is separate

## Related ADRs
- [[ADR-020-approval-binding]] — the hash chain
- [[ADR-028-browser-layer]] — the form browser it stays out of
- [[ADR-005-async-first]] — event-loop limits in Studio
- [[ADR-030-live-submit-protocol]] — résumé hash checked before submit

## Related
- [[Decisions MOC]]
- [[Ch11-workflow-patterns]]
- [[Tailor (subgraph)]]
- [[lib-playwright]]
