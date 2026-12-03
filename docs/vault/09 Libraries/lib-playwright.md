---
type: library
tags: [jobhunt/library, jobhunt/browser]
source: pyproject.toml, uv.lock, src/jobhunt/core/browser.py, src/jobhunt/tailor/render.py
milestone: M0
aliases: [playwright, async_playwright]
---

# lib-playwright

> **Async browser automation. It fills application forms, scans Naukri in your Chrome, and prints résumé PDFs from a separate headless Chrome.**

## Version
- `playwright>=1.50` (runtime); locked **1.65.2**. It uses your installed Chrome (`channel="chrome"`), so no browser download is needed. `channel = ""` switches to Playwright's own Chromium.

## Why it was chosen
- [[ADR-028-browser-layer]]: one injected `BrowserProvider` with launch and attach modes and a cross-process lock. [[ADR-043-forms-in-your-chrome]] makes attach the owner's mode.
- [[ADR-025-pdf-and-artifacts]]: PDFs come from a separate headless browser, not a Chrome subprocess or a PDF library.
- [[ADR-005-async-first]]: async API, Proactor loop.

## Where it is used
| Module | Use |
|---|---|
| [[core-browser]] | `async_playwright()`, `chromium.launch(channel=, headless=)`, `new_context(viewport 1280×900)`, `connect_over_cdp`, `page.screenshot` / `page.content` for failure snapshots |
| [[apply-channels-greenhouse]], [[apply-channels-portal]], [[apply-channels-naukri]] | `locator`, `fill`, `select_option`, `check`, `set_input_files`, `keyboard.type/press`, `evaluate`, `inner_text`, `wait_for_timeout` |
| [[apply-form-agent]] | read-only tools over the open page |
| [[discover-sources-naukri]] | `goto`, `content`, `inner_text` on search pages |
| [[tailor-render]] | `set_content` + `page.pdf` (A4), with a compact layout if it saves a page |
| `tests/browser_fakes.py` | `FixtureBrowser`: real headless Chrome; `page.route("**/*")` answers from local HTML |

## Gotchas
- On Windows, subprocesses need the Proactor loop, so there are no browser nodes inside `langgraph dev` (Selector loop).
- A page can't be checkpointed, so it never outlives the node that opened it.
- A launched browser has `navigator.webdriver` set to true and draws bot checks ([[Ch12-browser-nodes]]).
- React can drop a typed value, so the filler waits before reading back. Greenhouse replaces the file input after an upload.

## Related
- [[lib-chrome-cdp]]
- [[Launch vs attach]]
- [[Route interception]]
- [[Failure snapshot]]
- [[Test fakes and fixtures]]
- [[Test suite#test_greenhouse_form.py]]
- [[Spikes]]
