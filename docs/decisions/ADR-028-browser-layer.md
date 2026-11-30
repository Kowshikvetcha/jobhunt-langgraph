# ADR-028: The form browser: an injected provider, launch by default, attach for logged-in sites, one lock

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M6a

## Context
From M6 the pipeline drives a real browser. Greenhouse forms are public; Naukri
(M7) needs the user's logged-in session. The old pipeline launched its own
Chrome for Greenhouse and attached over CDP for Naukri, with a msvcrt file
lock. A Playwright page cannot be checkpointed, several processes (runner,
CLI, console) can reach the same code, the old 09:30 scheduled task drives the
automation Chrome until it is switched off, and tests must not touch the
network or a live submit button.

## Options considered
1. **Always attach** to the automation Chrome over CDP. One browser for everything, but every form run depends on that Chrome being up, and runs collide with the old task while it is still enabled.
2. **Always launch** a fresh browser. Simple and isolated, but no logged-in session for Naukri.
3. **A provider with both modes**, chosen in settings, behind one cross-process lock, injected through Services.

## Decision
Option 3: `core.browser.BrowserProvider`, `services.browser`.
- `[browser] mode = "launch"` (default): installed Chrome (`channel = "chrome"`), headless, fresh profile, 1280×900, closed after each form.
- `mode = "attach"`: `connect_over_cdp(cdp_url)`, our own tab in the existing context, `bring_to_front`, on exit close only our tab and popups it opened; leaving Playwright only detaches.
- `page()` is an async context manager: lock → browser → page → close → unlock. `BrowserBusy` after `lock_timeout_seconds`; `BrowserUnavailable` when Chrome cannot be started or reached. Both are raised to the caller (the run stops; `continue` retries).
- `FileLock` (ported) on `state/browser.lock`, acquired in a polling async loop; the OS releases it if the process dies.
- `snapshot()` saves screenshot + HTML to `state/artifacts/snapshots/<date>/`, pruned after `snapshot_keep_days`; it never raises.
- Tests inject `tests/browser_fakes.FixtureBrowser`: real headless Chrome, every request answered from local HTML via `page.route`.

## Consequences
- M6a ran against live forms while the old scheduled task was still enabled: launch mode never touches the automation Chrome. Attach mode (M7) requires that task to be off.
- Headless launch may score worse with bot detection at submit time (the form carries invisible reCAPTCHA); M6b decides whether submits run headed or attached.
- The lock serialises all form work across processes, including dry runs.

## Links
- https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp
- `src/jobhunt/core/browser.py`, `src/jobhunt/core/services.py`, `config/settings.toml` `[browser]`
- `tests/browser_fakes.py`, `tests/test_form_rules.py`, `docs/learn/12-browser-nodes.md`
