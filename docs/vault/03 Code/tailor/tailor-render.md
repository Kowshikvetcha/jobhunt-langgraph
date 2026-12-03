---
type: module
tags: [jobhunt/module, jobhunt/tailor, jobhunt/browser]
source: src/jobhunt/tailor/render.py
milestone: M5
aliases: [tailor/render.py, jobhunt.tailor.render, render_pdf, md_to_html]
---

# tailor-render

> **Markdown résumé → HTML → A4 PDF, printed by a separate headless browser.**

## Purpose

Ported from the old pipeline's render script, now with async Playwright instead of a Chrome subprocess. Single column, real text, standard headings: parses cleanly in applicant tracking systems. If the normal layout spills onto another page, a tighter layout is tried and kept only when it saves a page. This is **not** the browser that fills forms: it is launched for the job and closed after, with no lock and no logged-in profile.

## Where it sits

Called by `render` in [[tailor-nodes]] (`md_to_html`, `page_html`, `render_pdf`).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `LAYOUTS` | const | `normal` and `compact` margins, font sizes, line heights, heading spacing |
| `_inline(text)` | helper | escape, then `**bold**` and `[label](http link)` |
| `md_to_html(md)` | function | headings `#`/`##`/`###`, `- ` lists, paragraphs |
| `page_html(body, layout)` | function | a full HTML page with the layout's CSS |
| `page_count(pdf)` | function | counts `/Type /Page` objects |
| `render_pdf(md, out, channel="chrome")` | async | launch headless Chrome (or Playwright's Chromium with `""`), print normal, retry compact if it saves a page, write the file; returns `{pages, layout}` |

## Design decisions

[[ADR-025-pdf-and-artifacts]] · [[ADR-028-browser-layer]]

## Concepts used

[[Content-addressed artifacts]] · [[Launch vs attach]]

## Libraries

[[lib-playwright]] · [[lib-python-stdlib]]

## Config and data

[[config-settings]] (`[tailor] pdf`, `browser_channel`) · [[Artifacts folder]]

## Tests

[[Test suite#test_tailor_rules.py]] · [[Test suite#test_tailor_graph.py]] (a real headless browser)

## Gotchas

- Chrome writes a creation date into the PDF, so re-rendering changes its hash.
- `langgraph dev` may run an event loop without subprocess support: the PDF fails and is reported; Markdown and HTML are still written.
- The file write runs in `asyncio.to_thread` (blocking I/O in async code).

## Related

[[pkg-tailor]] · [[tailor-nodes]] · [[core-browser]] · [[Artifacts folder]] · [[Ch11-workflow-patterns]]
