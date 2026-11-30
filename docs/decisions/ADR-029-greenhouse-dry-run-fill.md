# ADR-029: Greenhouse forms are filled in a dry run: approved answers only, everything read back, the form as read back in the packet

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M6a

## Context
The approval packet held the résumé and the answers, but not the form itself:
what a field ends up holding can differ from what was typed (re-renders,
dropdown quirks, a country shown as "+91", a file input that disappears). The
old filler read values back, but skipped any field whose read-back raised (fail
open) and hard-coded the phone's country. Some required fields exist only on
the page, not in the form's API.

## Options considered
1. **Fill at submit time only** (M6b), approve the answers blind to the form. You never see what the form holds.
2. **Fill inside `prepare`.** Mixes a browser side effect into the node that builds the hashed packet.
3. **A `fill_form` node** after the join and before `prepare`: fill from the approved answers, read everything back, scan for unplanned required fields, screenshot, never submit; the report goes into the packet.

## Decision
Option 3.
- `apply/form.form_plan` maps answer items with status `ok` to `FieldPlan`s (the résumé field gets the tailored PDF; phone and the city field get their own kinds; non-required self-identification is `voluntary`). Skipped items stay blank.
- `apply/channels/greenhouse.fill_form` opens `job-boards.greenhouse.io/embed/job_app?...` (refuses a redirect off greenhouse.io), fills each kind (text, react-select, checkboxes, phone + Country picker, geocoded city by clicking a suggestion — no setter fallback, file), waits `READBACK_SETTLE_MS`, then reads **every** field back; an error while reading counts as wrong.
- Matching stays strict (`match_option`, never substrings); the city accepts only a suggestion that IS the city (`place_score`); the country accepts its calling code derived from `data/facts.toml`.
- After filling, required controls still empty and not in the plan are reported as problems.
- Status `filled` or `problems` (voluntary failures are warnings); `refused`, `error`, `blocked`, `not_supported`, `skipped` otherwise. A snapshot is saved for anything but `filled`.
- The packet's `form` holds each field's label, wanted and read-back value, problems, warnings and the screenshot path; the packet hash covers it. `GRAPH_VERSION = "application-v4"`.
- Answers parse `location_questions` and `compliance` (EEOC) too.

## Consequences
- You approve what the form held when read back, with a screenshot.
- M6b's submit must refill and re-verify before clicking (a page cannot survive the pause), and refuse unless the result matches the approved read-back.
- Only Greenhouse is filled; other ATS show `not_supported` until M6c.
- Fields that are optional and unanswered (education, cover letter) are left blank.

## Links
- `src/jobhunt/apply/channels/greenhouse.py`, `src/jobhunt/apply/form.py`, `src/jobhunt/apply/nodes.py` (`fill_form`)
- `tests/fixtures/greenhouse_form.html`, `tests/test_greenhouse_form.py`, `tests/test_application_form.py`
- ADR-020 (approval binding), ADR-023 (answers subgraph), ADR-028 (browser layer)
