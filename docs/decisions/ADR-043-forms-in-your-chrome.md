# ADR-043: Forms run in your automation Chrome (attach), started on demand

- **Status:** accepted (refines ADR-028)
- **Date:** 2026-12-01
- **Milestone:** after M10 (going live)

## Context
ADR-028 made "launch" the default: a separate Chrome per form with a fresh,
throwaway profile, so your own browsers are never touched. On the first live
day every Greenhouse submit from that browser was answered with an emailed
security code ("to confirm you're a human"), and one form site showed a bot
check. A fresh profile with no history, started by Playwright, is marked as
automation-controlled (`navigator.webdriver` is true), which bot checks score
low. Your own application, made by hand, needed no code.

## Options considered
1. **Keep "launch"** and keep answering the codes: works, but every submit
   waits on an email, and other sites hand off with a captcha.
2. **Make the throwaway browser look human**: stealth patches, faked
   fingerprints, simulated mouse movement, captcha solving. Rejected: these
   exist to defeat checks that confirm a person is applying. jobhunt never
   works around a bot check (ADR-034); it hands it to you.
3. **Use your own automation Chrome** ("attach"): a normal Chrome with its own
   persistent profile and a debugging port, already used for Naukri (M7).
   Cookies and history persist, it is not marked as automation-controlled,
   and you can sign in to it. Codes and captchas may still appear; you see
   them in that window.

## Decision
Option 3, as your setting (`data/preferences.toml`: `[browser] mode = "attach"`
and `[runner] chrome_command`). The default in config stays "launch" for a
fresh install. The browser layer now starts that Chrome when its port is
closed (`core.browser.ensure_chrome`, moved from the runner), so the CLI, the
console and the daily run all find it. jobhunt opens its own tab and closes
only that tab.

## Consequences
- Checked on a live Greenhouse form: the page loads in your Chrome with
  `navigator.webdriver` false (true in the throwaway browser).
- One jobhunt process at a time still drives forms (the lock); your other tabs
  are never navigated.
- Whether codes become rarer is to be seen on the next live submits; the
  emailed-code reader (ADR-031) and the receipt check stay in place.
- Next step if checks keep appearing: you press Submit yourself in that
  window (jobhunt fills, reads back and stops).

## Links
- `src/jobhunt/core/browser.py` (`ensure_chrome`, `_attached`); ADR-028, ADR-031, ADR-034, ADR-035
