---
type: module
tags: [jobhunt/module, jobhunt/apply, jobhunt/forms, jobhunt/browser]
source: src/jobhunt/apply/channels/portal.py
milestone: M6c
aliases: [apply/channels/portal.py, jobhunt.apply.channels.portal, portal filler, generic filler, PortalField, ENUMERATE_JS]
---

# apply-channels-portal

> **The generic reader and filler for Lever, Ashby, Workable, SmartRecruiters, Recruitee and Breezy: the page itself is the list of questions.**

## Purpose

These ATS publish no question API, so the form exists only as a page. This module reads it in code (ported and tightened from the old pipeline's generic filler), fills it **by field key**, reads everything back, and offers the submit-time helpers. Rules (ADR-029, unchanged): fill only from the plan; read everything back; an error while reading counts as wrong; never press Enter in a field; never click anything that could submit while filling; the page is only ever the posting's own site or the ATS's domains.

## Where it sits

- `read_form` in [[apply-nodes]] calls `form_url`, `needs_handoff`, `allowed_hosts`, `site_of`, `read_form`, `public_fields`, `questions_from`; it falls back to [[apply-form-agent]] (which reuses this module's page helpers).
- `fill_form` ([[apply-nodes]]) and `submit` ([[apply-submit]]) reach `fill_form`, `submit_button`, `wait_outcome`, `enter_code` through `channels.target()` ([[pkg-apply-channels]]).
- Shares comparisons with [[apply-channels-greenhouse]]; dates from [[answers-dates]]; `match_option`, `norm_label`, `EEO_RE` from [[answers-resolvers]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `FORM_URLS`, `ATS_DOMAINS`, `PORTAL_ATS` | const | where each ATS shows its form; its own domains; the supported ATS list |
| `HANDOFF_HOSTS` | const | Workday, Avature, iCIMS, Taleo, SuccessFactors, Oracle Cloud, BrassRing: you apply by hand |
| `PortalField` | TypedDict | `key`, `label`, `kind`, `required`, `options`, `values`, `selector`, `items`, `fmt` |
| `site_of`, `allowed_hosts`, `host_allowed`, `needs_handoff`, `form_url` | function | host rules and the form URL from ATS ids |
| `ENUMERATE_JS` | const (JS) | walks the document and open shadow roots, tags each control `data-jh-id`, returns fields with keys, labels, kinds, required flags |
| `READ_JS`, `FILE_SHOWN_JS` | const (JS) | read one control's value; find an uploaded file's name near the field |
| `clean_label` | function | one line, required markers removed |
| `enumerate_fields(target)` | async | runs the enumerator; drops placeholder options; makes keys unique (`#2`, `#3`) |
| `find_form_target(page)` | async | the page or the same-site / ATS iframe with the most fields |
| `REVEAL_RE`, `reveal_candidates`, `click_reveal` | const / async | visible "Apply"-like buttons; click one, only staying on the posting's site |
| `wait_fields`, `bot_check`, `password_field`, `open_combobox`, `combobox_options` | async | wait for React forms; captcha frame; account wall; read-only combobox choices |
| `open_form(page, url, allowed, reveal=...)` | async | goto with host checks before and after; re-click the stored reveal button by its exact text |
| `read_form(page, url, allowed)` | async | status `read`, `incomplete`, `handoff` or `refused`; never types or submits |
| `public_fields`, `QUESTION_KINDS`, `questions_from` | function | fields without selectors for state; fields as `Question`s (id = key, EEO section by label) |
| `write(target, page, f, item, value)` | async | writes one field by widget kind; returns the option label it chose |
| `read`, `matches` | async / function | strict read-back per kind |
| `fill_form(page, url, plan, allowed=..., reveal=..., phone_intl=...)` | async | the dry-run fill, same report shape as Greenhouse's |
| `SUBMIT_RE`, `SUBMIT_CONTAINS_RE`, `find_submit`, `submit_button` | const / async | the first visible button fully labelled like a submit, else one that starts so with no "later/draft/cancel/not" words |
| `EXTRA_CONFIRM`, `confirmation`, `FORM_ERROR`, `form_error`, `page_error`, `wait_outcome` | const / async | confirmation in any frame; the site's own "needs corrections" banner ends the wait as `form_error` |
| `enter_code` | async | raises: security codes are Greenhouse-only |

## How it works

**Field key** — `name:<attr>`, else a stable `id:<id>` (generated React ids and random tails excluded), else `label:<normalised label>`, with `#2` for repeats. `data-jh-id` tags are only valid until the next enumeration; keys survive page loads days apart.

**Label** — accessible-name order: `aria-labelledby`, `aria-label`, `<label for>` (minus the control's own box text), enclosing `<label>`, the field's own **block** (largest ancestor holding only this field's controls), then placeholder / title. Rendered text only.

**Widgets** — text, textarea, select, radio group, checkbox, checkbox group, Yes/No `button[aria-pressed]` pairs (Ashby), combobox (typed or read-only), date (from `type=date`, a date-format placeholder or a date picker), file.

**`read_form`** — `open_form`; no fields → if exactly one Apply button, click it (stored as `reveal`); a captcha frame with no form → `handoff`; read-only combobox options are read by opening them; a password field → `handoff`; required fields without labels → `incomplete` (the agent may help).

**`fill_form`** — re-open (same reveal), write each plan item **by key** (phone gets the E.164 number on text fields; relative dates are dated on the day of filling, in the field's format), **enumerate again**, read back and compare strictly, then report required fields outside the plan.

## Design decisions

[[ADR-032-portal-forms-read-from-the-page]] · [[ADR-033-form-agent-constrained-reader]] · [[ADR-034-handoff-to-you]] · [[ADR-029-greenhouse-dry-run-fill]] · [[ADR-030-live-submit-protocol]] · [[ADR-043-forms-in-your-chrome]]

## Concepts used

[[Field key]] · [[Accessible name]] · [[Read-back]] · [[Hand-off]] · [[Fail closed]] · [[Prompt injection defence]] · [[Dry run vs live]]

## Libraries

[[lib-playwright]] · [[lib-chrome-cdp]] · [[lib-python-stdlib]]

## Tests

[[Test suite#test_portal_form.py]] · [[Test suite#test_portal_flow.py]] · [[Test suite#test_form_agent.py]] · [[Test fakes and fixtures]]

## Gotchas

- `# LEARN:` enumerate **again** before reading back: a re-render may replace elements, and the first enumeration's tags would point at nothing.
- `# LEARN:` a date answer may be relative ("in 30 days"); it becomes a date when the form is filled, in the field's own format.
- `# LEARN:` masked date pickers (Workable) drop a value set in one go by `fill()`: type keys one at a time. Use `focus()` not `click()`: a cookie dialog may cover the page.
- `# LEARN:` a `form_error` ends the post-click wait at once; it is shown to you, not acted on: you still answer "did it go through?".
- Workable's file input id ends in a random tail that changes on every load; such ids fall back to the label key.
- A posting page that shows an "Apply" button and no fields after a short grace period is not waited on for the full timeout.
- Never Enter: a free-text combobox with no suggestions gets Tab, and the read-back decides whether the text stuck.

## Related

[[pkg-apply-channels]] · [[apply-channels-greenhouse]] · [[apply-form-agent]] · [[apply-nodes]] · [[apply-submit]] · [[answers-questions]] · [[Ch14-agents]] · [[Ch12-browser-nodes]]
