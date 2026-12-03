---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/browser]
source: src/jobhunt/core/browser.py, src/jobhunt/core/settings.py
milestone: M6a
aliases: [browser mode, CDP attach, automation Chrome, BrowserProvider, ensure_chrome]
---
# Launch vs attach

> **In one sentence:** the two browser modes — **launch** starts a fresh headless Chrome per form and closes it; **attach** opens jobhunt's own tab in your logged-in automation Chrome over the Chrome DevTools Protocol (CDP).

## Why it matters here
Public forms need no login and your own browser should not be touched; Naukri needs your session; and a throwaway Playwright profile looks like a bot ([[ADR-028-browser-layer]], [[ADR-043-forms-in-your-chrome]]).

## How jobhunt uses it
- `BrowserProvider.page(headless=None, attach=False)` in [[core-browser]]: takes the cross-process file lock (`state/browser.lock`), then `_launched` or `_attached` (`connect_over_cdp(cdp_url)`), yields one page, closes only its own tab.
- `[browser] mode` in [[config-settings]] defaults to `launch`; ADR-043 sets `attach` in your private preferences ([[data-preferences]]). Naukri always calls `page(attach=True)`.
- `ensure_chrome` starts the automation Chrome with `[runner] chrome_command` when its port is closed; `runner.chrome_ready` checks it.

## The shape
```python
async with services.browser.page() as page:      # lock -> browser -> our own tab
    report = await greenhouse.fill_form(page, url, plan, ...)
                                                  # tab closed, lock released
```

## Gotchas
- On the first live day every Greenhouse submit from "launch" drew an emailed code: Playwright's fresh profile has `navigator.webdriver` true; attached Chrome does not. Faking a human was ruled out.
- Chrome 136+ ignores `--remote-debugging-port` on the default profile: the automation Chrome needs its own `--user-data-dir`.
- `langgraph dev` runs on the Selector loop: no browser nodes in Studio ([[Agent Server and Studio]]).

## Learn more
[[Ch12-browser-nodes]] · [[Ch02-tooling]] · [[ADR-028-browser-layer]] · [[ADR-043-forms-in-your-chrome]]

## Related
[[lib-playwright]] · [[lib-chrome-cdp]] · [[Dependency injection]] · [[Failure snapshot]] · [[Idle timeout and heartbeat]]
