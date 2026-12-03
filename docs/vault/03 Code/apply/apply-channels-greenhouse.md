---
type: module
tags: [jobhunt/module, jobhunt/apply, jobhunt/forms, jobhunt/browser]
source: src/jobhunt/apply/channels/greenhouse.py
milestone: M6a
aliases: [apply/channels/greenhouse.py, jobhunt.apply.channels.greenhouse, Greenhouse filler, FieldPlan, FieldResult]
---

# apply-channels-greenhouse

> **Fills a Greenhouse application form from your approved answers, reads every field back, never clicks submit — plus the submit-time helpers the protocol uses.**

## Purpose

Ported from the old pipeline's filler to async Playwright, against the form as Greenhouse renders it today (`job-boards.greenhouse.io/embed/job_app`, checked on live postings in M6a). Rules (ADR-029): fill only from the plan; a fill call proves nothing, so every field is **read back** and anything that cannot be read back counts as wrong; after filling, scan for required fields the plan did not cover; never click submit while filling.

## Where it sits

- Chosen by `channels.target()` ([[pkg-apply-channels]]) for channel `greenhouse`; called by `fill_form` in [[apply-nodes]] and `_fill_and_click` in [[apply-submit]].
- Defines `FieldPlan` / `FieldResult`, used by [[apply-form]] and [[apply-channels-portal]] (which also reuses `CONFIRM_TEXTS`, `phone_matches`, `place_score`, `text_matches`).
- Option matching: `match_option`, `norm_label` from [[answers-resolvers]].

## Widgets it knows

| Kind | Markup | How it is filled / read back |
|---|---|---|
| text / textarea | `<input id="question_123">` | `fill`, `input_value` |
| select | react-select combobox in `div.select__control`, or native `<select>` | open, filter, click the matching option; read `.select__single-value` |
| multiselect | checkboxes `name="question_123[]"`, or a multi react-select | check / pick each; all wanted values must be held |
| phone | `#country` react-select + `<input id="phone" type="tel">` | country first, then the number; digits must survive reformatting |
| location | react-select `#candidate-location` with geocoded suggestions | click the suggestion that IS the city (`place_score`) |
| file | `<input type="file" id="resume">` | `set_input_files`; read the file name from the upload display |
| EEO | react-selects `#gender`, `#veteran_status`, race behind Hispanic/Latino | from facts or declined |

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `FORM_URL`, `form_url(token, job_id)` | const / function | the Greenhouse-hosted form, never the board's `absolute_url` |
| `FieldPlan`, `FieldResult` | TypedDict | one planned field; one read-back result (`wanted`, `got`, `ok`, `note`) |
| `on_greenhouse(url)` | function | host is `greenhouse.io` or a subdomain |
| `value_matches`, `text_matches`, `phone_matches` | function | strict comparisons; a committed country may read back as its calling code |
| `find_control`, `checkbox_states`, `select_text` | async | locate a control by id/name; read checkbox labels / committed select values |
| `place_score(option, wanted)` | function | `None` unless the suggestion is the city itself; else how many state/country parts it names |
| `_wait_option`, `_open_and_choose` | async | poll an async menu for the strict match; fall back to browsing with ArrowDown |
| `pick`, `pick_many`, `fill_text`, `upload`, `file_name`, `pick_location` | async | commit one kind of value and report whether the control now holds it |
| `RACE_GATE`, `_race_behind_gate`, `_race_via_gate` | const / async | the race select appears only after the Hispanic/Latino one |
| `unfilled_required`, `page_errors` | async | required controls still empty; visible error texts |
| `_fill_one`, `_read_back` | async | per-kind fill and per-kind read-back |
| `fill_form(page, url, plan, ...)` | async | the whole dry-run fill; returns status `filled` / `problems` / `refused` |
| `CONFIRM_TEXTS`, `OTP_INPUTS` | const | thank-you phrases; the security-code boxes |
| `submit_button`, `confirmation`, `wait_outcome`, `enter_code` | async | used only by [[apply-submit]] after every gate |

## How `fill_form` works

1. `goto(url)`; a redirect off greenhouse.io → `refused` (nothing filled). No `#first_name` within the timeout → `problems` ("posting closed?").
2. Wait for `networkidle` (react-selects only work once React has started), then fill every plan item; failed items get one more try after `RETRY_AFTER_MS`.
3. Wait `READBACK_SETTLE_MS`, read **every** field back; a read error counts as wrong. Failures go to `problems`, or to `warnings` when the field is voluntary.
4. `unfilled_required` adds required controls not in the plan; full-page screenshot.
5. Return `{status, url, final_url, fields, problems, warnings, unfilled, page_errors, screenshot}`.

After the click, `wait_outcome` polls for a thank-you text / confirmation URL (`confirmed`) or the security-code inputs (`otp`); `enter_code` types one character per box and submits.

## Design decisions

[[ADR-029-greenhouse-dry-run-fill]] · [[ADR-030-live-submit-protocol]] · [[ADR-031-gmail-security-codes]] · [[ADR-028-browser-layer]] · [[ADR-043-forms-in-your-chrome]]

## Concepts used

[[Read-back]] · [[Fail closed]] · [[Dry run vs live]] · [[Security codes]] · [[Launch vs attach]]

## Libraries

[[lib-playwright]] · [[lib-chrome-cdp]]

## Tests

[[Test suite#test_greenhouse_form.py]] · [[Test suite#test_form_rules.py]] · [[Test suite#test_application_form.py]] · [[Test suite#test_submit_flow.py]] · [[Test fakes and fixtures]]

## Gotchas

- `# LEARN:` text boxes work as soon as the HTML is there; react-select dropdowns only once React has started. Seen live: on one load every dropdown failed while every text box filled. Hence the network-idle wait and one retry per failed field.
- `# LEARN:` read **everything** back; an error while reading counts as wrong (the old filler skipped such fields).
- `# LEARN:` when the race question must be answered (not declined), answer the Hispanic/Latino question first from your facts; the race select appears only after it (seen live on two forms).
- Greenhouse replaces the file input after an upload: the read-back reads the displayed file name.
- Typing in the city field never sets React's state; only clicking a suggestion does. No suggestion, no location (the old setter fallback is gone).
- A menu that is already open and has no match ends the wait quickly instead of waiting the full timeout.

## Related

[[pkg-apply-channels]] · [[apply-channels-portal]] · [[apply-form]] · [[apply-nodes]] · [[apply-submit]] · [[core-browser]] · [[Ch12-browser-nodes]]
