---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/browser, jobhunt/apply]
source: src/jobhunt/core/browser.py
milestone: M6a
aliases: [core/browser.py, jobhunt.core.browser, BrowserProvider, FileLock, snapshot]
---

# core/browser.py

> **`BrowserProvider`: one Playwright page at a time, behind a cross-process lock, either in a fresh Chrome (launch) or as a new tab in your automation Chrome (attach). Also failure snapshots.**

## Purpose

The browser that fills application forms. Nodes ask for a page with `async with services.browser.page() as page:`. The provider takes a cross-process file lock, opens Playwright, hands over a page, and on exit closes the tab or browser and releases the lock. Two modes ([[ADR-028-browser-layer]]):

- **launch** — a separate Chrome with a fresh profile for each form, closed afterwards.
- **attach** — your logged-in automation Chrome over CDP. jobhunt opens its **own** tab, never navigates yours, and on exit closes only that tab and its popups. Closing the CDP connection only detaches.

`snapshot()` saves a screenshot and the HTML when something goes wrong.

## Where it sits

- **Built by:** [[core-services]] with `[browser]`, `paths.browser_lock` and `[runner] chrome_command` / `chrome_wait_seconds`.
- **Used by:** [[apply-nodes]], [[apply-submit]], [[apply-channels-greenhouse]], [[apply-channels-portal]], [[apply-channels-naukri]], [[discover-sources-naukri]] (scan in the browser), [[runner]] (`ensure_chrome` before the run).
- **Calls:** [[core-settings]] (`BrowserSettings`) and Playwright.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `SCREENSHOT_TIMEOUT_MS` | const | 10 s |
| `BrowserBusy` / `BrowserUnavailable` | exceptions | another process holds the lock / no browser could be started or reached |
| `FileLock(path, what)` | class | exclusive non-blocking OS lock (`msvcrt` on Windows, `fcntl` elsewhere); the OS drops it if the process dies |
| `FileLock.try_acquire` / `.release` / `async .acquire(wait)` | methods | `acquire` polls every 0.5 s until the timeout, then raises `BrowserBusy` |
| `cdp_up(cdp_url)` | function | is anything listening on the CDP port |
| `ensure_chrome(cdp_url, cmd, wait)` | async function | starts your automation Chrome as a detached process if needed and waits for the port; returns `(ready, why_not)` |
| `BrowserProvider.page(headless, attach)` | async context manager | lock → Playwright → launched or attached page → cleanup → unlock |
| `._launched` | private | Chromium 1280×900, `en-US`, 15 s default timeout, navigation timeout from settings |
| `._attached` | private | `connect_over_cdp`, first context, new tab, `bring_to_front`, closes own tab and popups it opened |
| `prune_snapshots(base, keep_days)` | function | deletes dated snapshot folders older than the limit |
| `snapshot(page, base, job_id, tag, note, keep_days)` | async function | full-page PNG first (with timeout), then HTML with a header comment; never raises |

## How it works

```mermaid
sequenceDiagram
    participant N as node
    participant P as BrowserProvider
    participant L as FileLock
    participant C as Chrome
    N->>P: async with page()
    P->>L: acquire(lock_timeout)
    alt attach
        P->>C: ensure_chrome + connect_over_cdp
        P->>C: new tab in logged-in context
    else launch
        P->>C: launch fresh Chromium
    end
    P-->>N: page
    N->>P: exit
    P->>C: close own tab+popups / close browser
    P->>L: release (direct call)
```

## Design decisions

- [[ADR-028-browser-layer]] — launch vs attach, the lock, snapshots.
- [[ADR-043-forms-in-your-chrome]] — every form now runs in your automation Chrome, after a throwaway profile drew an emailed security code on each submit.
- [[ADR-035-naukri-scan-in-the-browser]] — Naukri needs your session.

## Concepts used

[[Launch vs attach]] · [[Failure snapshot]] · [[Dependency injection]] · [[Runtime context]] · [[Idle timeout and heartbeat]]

## Libraries

[[lib-playwright]] · [[lib-chrome-cdp]] · [[lib-python-stdlib]] (`msvcrt`/`fcntl`, `subprocess`, `socket`)

## Config and data

`[browser]` (`mode`, `headless`, `channel`, `cdp_url`, `lock_timeout_seconds`, `navigation_timeout_seconds`) and `[runner] chrome_command` in [[config-settings]]; snapshots go to the [[Artifacts folder]].

## Tests

[[Test suite#test_greenhouse_form.py]] · [[Test suite#test_portal_form.py]] · [[Test suite#test_application_form.py]] use the fixture browser from [[Test fakes and fixtures]] instead of a real Chrome.

## Gotchas

- From the `# LEARN:` docstring: the browser is a **dependency** in the run's context, like the models, so tests hand in a fixture browser that serves local HTML.
- A Playwright page cannot be checkpointed, so a page never outlives the node that opened it.
- The lock is released by a direct call, not in a thread. An awaited release could itself be cancelled (for example by an idle timeout), leaving the lock held.
- In attach mode the tab is brought to the front: Chrome throttles background tabs, which caused spurious timeouts.
- The screenshot is taken before the HTML because it has a timeout. A hung renderer fails fast, and the HTML (which has no timeout) is then skipped.

## Related

- [[Launch vs attach]]
- [[apply-submit]]
- [[Form agent]]
- [[Failure snapshot]]
- [[lib-playwright]]
- [[Runbook - troubleshooting]]
- [[pkg-core]]
