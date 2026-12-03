---
type: library
tags: [jobhunt/library, jobhunt/browser]
source: src/jobhunt/core/browser.py, config/settings.toml, scripts/spikes/win_playwright_cdp.py
milestone: M0
aliases: [Chrome DevTools Protocol, CDP, connect_over_cdp, automation Chrome]
---

# lib-chrome-cdp

> **Google Chrome plus the Chrome DevTools Protocol. In attach mode jobhunt drives your own logged-in "automation Chrome" through its debugging port and opens and closes only its own tab.**

## What it is
- Chrome started with `--remote-debugging-port` exposes CDP. Playwright's `chromium.connect_over_cdp(url)` attaches to it without launching anything.
- Settings: `[browser] mode` (`launch` by default), `cdp_url = "http://127.0.0.1:9222"`, and `[runner] chrome_command` / `chrome_wait_seconds` (start it when it is down). See [[config-settings]].

## Why
- [[ADR-028-browser-layer]]: attach for logged-in sites. [[ADR-035-naukri-scan-in-the-browser]] / [[ADR-036-naukri-apply-after-approval]]: Naukri always attaches.
- [[ADR-043-forms-in-your-chrome]]: a persistent profile is not marked automation-controlled (`navigator.webdriver` false), so forms run there too.

## Where it is used
- [[core-browser]]: `cdp_up()` probes the port, `ensure_chrome()` starts `chrome_command` detached and waits, and `_attached()` uses `browser.contexts[0]` (the logged-in profile), a new tab and `bring_to_front()`. On exit it closes its tab and any popups the tab opened. Leaving Playwright only detaches.
- `page(attach=True)` callers: [[apply-nodes]], [[apply-submit]], [[discover-nodes]] (Naukri). [[runner]] also calls `ensure_chrome`. [[cli]] doctor checks port 9222.
- The M0 spike `win_playwright_cdp.py` attached to a throwaway headless Chrome on port 9333 ([[Spikes]]).

## Gotchas
- Chrome 136+ ignores `--remote-debugging-port` on the default profile, so it always needs its own `--user-data-dir`.
- Background tabs are throttled, which causes spurious timeouts. `bring_to_front()` avoids that.
- Your other tabs are never navigated. The file lock means only one jobhunt process drives forms at a time.
- Attach mode needs any older scheduled task that drives the same Chrome switched off.

## Related
- [[lib-playwright]]
- [[Launch vs attach]]
- [[Hand-off]]
- [[Ch12-browser-nodes]]
- [[Ch02-tooling]]
- [[Safety model]]
