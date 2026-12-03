---
type: adr
tags: [jobhunt/adr, jobhunt/browser]
source: docs/decisions/ADR-028-browser-layer.md
milestone: M6a
aliases: [ADR-028, "ADR 028", Browser layer decision]
---

# ADR-028: The form browser — an injected provider, launch by default, attach for logged-in sites, one lock

> **`core.browser.BrowserProvider` (as `services.browser`) hands a node one page inside `async with`: lock → browser → own tab → close → unlock; `launch` mode by default, `attach` over CDP for logged-in sites; failure snapshots.**

## Status
Accepted · **M6a** · 2026-11-30 (default refined by [[ADR-043-forms-in-your-chrome]])

## Context
- From M6 the pipeline drives a real browser. Greenhouse forms are public; Naukri (M7) needs the user's logged-in session.
- A Playwright page cannot be checkpointed; several processes (runner, CLI, console) reach the same code; the old scheduled task still drove the automation Chrome; tests must never touch the network or a live submit button.

## Decision
- **Option 3:** a provider with both modes, chosen in settings, behind one cross-process lock, injected through Services.
- `[browser] mode = "launch"` (default): installed Chrome (`channel = "chrome"`), headless, fresh profile, 1280×900, closed after each form.
- `mode = "attach"`: `connect_over_cdp(cdp_url)`, our own tab in the existing context, `bring_to_front`; on exit close only our tab and popups it opened.
- `page()` is an async context manager. `BrowserBusy` after `lock_timeout_seconds`; `BrowserUnavailable` when Chrome can't be started/reached — both raised (the run stops; `continue` retries).
- `FileLock` (ported) on `state/browser.lock`, polled asynchronously; the OS releases it if the process dies.
- `snapshot()` saves screenshot + HTML under `state/artifacts/snapshots/<date>/`, pruned after `snapshot_keep_days`; it never raises.
- Tests inject `FixtureBrowser`: real headless Chrome, every request answered from local HTML via `page.route`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Always attach to the automation Chrome | every run depends on it being up; collides with the old task |
| Always launch a fresh browser | no logged-in session for Naukri |
| **Provider with both modes + one lock** (chosen) | isolated by default, session when needed |

## Consequences / trade-offs
- M6a ran against live forms while the old task was still enabled (launch never touches the automation Chrome); attach mode needs that task off.
- Headless launch may score worse with bot detection at submit time — later settled by [[ADR-043-forms-in-your-chrome]].
- The lock serialises all form work across processes, dry runs included.

## Where in the code
- [[core-browser]] — `BrowserProvider`, `FileLock`, `snapshot`, `ensure_chrome`
- [[core-services]] — `services.browser`
- [[config-settings]] — `[browser]`
- [[Test fakes and fixtures]] — `FixtureBrowser`
- [[Test suite#test_form_rules.py]]

## Concepts
- [[Launch vs attach]] · [[Failure snapshot]] · [[Route interception]]
- [[Dependency injection]] · [[Runtime context]]

## Related ADRs
- [[ADR-005-async-first]] — Proactor loop requirement
- [[ADR-029-greenhouse-dry-run-fill]] — first user of the provider
- [[ADR-035-naukri-scan-in-the-browser]] — attach mode in use
- [[ADR-043-forms-in-your-chrome]] — attach becomes the owner's setting

## Related
- [[Decisions MOC]]
- [[Ch12-browser-nodes]]
- [[lib-playwright]]
- [[lib-chrome-cdp]]
