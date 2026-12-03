---
type: package
tags: [jobhunt/package, jobhunt/apply, jobhunt/forms]
source: src/jobhunt/apply/channels/__init__.py
milestone: M6a
aliases: [apply/channels, jobhunt.apply.channels, channels.target, channels.module]
---

# pkg-apply-channels

> **The code that fills one kind of application form; `__init__.py` picks the right module and its options for a thread.**

## Purpose

A *channel* is how a job's application form is reached. Both form-filler modules expose the same calls — `fill_form(page, url, plan, ...)`, `submit_button(page)`, `wait_outcome(page, timeout)`, `enter_code(page, code)` — so `fill_form` ([[apply-nodes]]) and `submit` ([[apply-submit]]) work with either. Naukri has its own path in both nodes; hand-off has no filler at all.

## The channels

| Channel | Module | Questions come from | Milestone |
|---|---|---|---|
| `greenhouse` | [[apply-channels-greenhouse]] | Greenhouse's public API ([[answers-questions]]); its widgets are known | M6a |
| `lever`, `ashby`, `workable`, `smartrecruiters`, `recruitee`, `breezy` | [[apply-channels-portal]] | the page itself (`read_form`) | M6c |
| `naukri` | [[apply-channels-naukri]] | the drawer after Apply (driven by `_apply_on_naukri` in [[apply-submit]]) | M7 |
| `handoff` | none | — you apply by hand; the thread waits (`handoff` pause) | M6c |

The channel is set by `load_job` (from the job's ATS) and may be changed to `handoff` by `read_form` ([[apply-nodes]]).

## Key contents of `__init__.py`

| Name | Kind | What it does |
|---|---|---|
| `module(channel)` | function | `greenhouse` for channel `greenhouse`, otherwise `portal` |
| `target(state, facts)` | function | `(module, form URL, fill options)` for this thread |

`target` for Greenhouse: URL from `greenhouse.form_url(board_token, ats_job_id)`; options `country` (identity), `calling_code` (from `apply/form.calling_code`), and `hispanic` (only when the facts' EEO mode is "answer", because the race select may hide behind that question). For the portal: URL from the stored `reading`, options `allowed` (hosts), `reveal` (the Apply button text to click again) and `phone_intl` (a form abroad gets the number with its country code). Imports are local to the functions to avoid import cycles with [[apply-form]].

## Modules in this package

- [[apply-channels-greenhouse]] — Greenhouse fill, read-back, submit helpers.
- [[apply-channels-portal]] — generic page reader and filler for six ATS.
- [[apply-channels-naukri]] — Naukri's Apply click and question drawer.

## Design decisions

[[ADR-029-greenhouse-dry-run-fill]] · [[ADR-032-portal-forms-read-from-the-page]] · [[ADR-034-handoff-to-you]] · [[ADR-036-naukri-apply-after-approval]] · [[ADR-028-browser-layer]]

## Concepts used

[[Read-back]] · [[Field key]] · [[Hand-off]] · [[Launch vs attach]] · [[Dependency injection]]

## Libraries

[[lib-playwright]] · [[lib-chrome-cdp]]

## Tests

[[Test suite#test_greenhouse_form.py]] · [[Test suite#test_portal_form.py]] · [[Test suite#test_naukri_flow.py]] · [[Test suite#test_application_form.py]]

## Related

[[pkg-apply]] · [[apply-nodes]] · [[apply-submit]] · [[apply-form]] · [[core-browser]] · [[Ch12-browser-nodes]] · [[Application (graph)]]
