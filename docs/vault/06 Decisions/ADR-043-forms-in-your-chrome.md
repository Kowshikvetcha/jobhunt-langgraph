---
type: adr
tags: [jobhunt/adr, jobhunt/browser]
source: docs/decisions/ADR-043-forms-in-your-chrome.md
milestone: "after M10"
aliases: [ADR-043, "ADR 043", Forms in your Chrome]
---

# ADR-043: Forms run in your automation Chrome (attach), started on demand

> **Refines [[ADR-028-browser-layer]]: the owner's setting is `[browser] mode = "attach"` — a persistent real profile that isn't flagged as automation — and `core.browser.ensure_chrome` starts that Chrome when its port is closed. No stealth tricks.**

## Status
Accepted (refines ADR-028) · **after M10** (going live) · 2026-12-01

## Context
- ADR-028 made "launch" (a throwaway profile per form) the default.
- On the first live day every Greenhouse submit from that browser drew an emailed "confirm you're a human" code, and one site showed a bot check. A fresh Playwright-launched profile has `navigator.webdriver` true, which bot checks score low. A hand-made application needed no code.

## Decision
- **Option 3:** use your automation Chrome (attach): a normal Chrome with its own persistent profile and a debugging port, already used for Naukri.
- Set in `data/preferences.toml` (`[browser] mode = "attach"`, `[runner] chrome_command`); the config default stays "launch" for a fresh install.
- `ensure_chrome` (moved from the runner into the browser layer) starts that Chrome when its port is closed, so CLI, console and daily run all find it.
- jobhunt opens its own tab and closes only that tab.

## Alternatives considered
| Option | Verdict |
|---|---|
| Keep "launch", keep answering codes | every submit waits on an email; other sites hand off with a captcha |
| Make the throwaway browser look human (stealth patches, fake fingerprints, simulated mouse, captcha solving) | **rejected**: these defeat checks meant to confirm a person is applying |
| **Attach to your own automation Chrome** (chosen) | persistent cookies, not flagged; codes/captchas, if any, appear in your window |

## Consequences / trade-offs
- Checked on a live Greenhouse form: `navigator.webdriver` false in your Chrome (true in the throwaway one).
- One jobhunt process at a time still drives forms (the lock); your other tabs are never navigated.
- Whether codes become rarer is still to be seen; the code reader and receipt check stay.
- Next step if checks persist: you press Submit yourself (jobhunt fills, reads back, stops).

## Where in the code
- [[core-browser]] — `ensure_chrome`, `_attached`
- [[runner]] — `chrome_ready`
- [[config-settings]] · [[data-preferences]]

## Concepts
- [[Launch vs attach]] · [[Hand-off]] · [[Security codes]]

## Related ADRs
- [[ADR-028-browser-layer]] · [[ADR-031-gmail-security-codes]] · [[ADR-034-handoff-to-you]] · [[ADR-035-naukri-scan-in-the-browser]]

## Related
- [[Decisions MOC]]
- [[Ch12-browser-nodes]]
- [[Runbook - live submit]]
- [[lib-chrome-cdp]]
