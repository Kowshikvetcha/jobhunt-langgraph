---
type: module
tags: [jobhunt/module, jobhunt/apply, jobhunt/forms]
source: src/jobhunt/apply/form.py
milestone: M6a
aliases: [apply/form.py, jobhunt.apply.form, form_plan, packet_form, resume_target]
---

# apply-form

> **Pure functions between answers and forms: approved answers → a fill plan, and a fill report → what the approval shows.**

## Purpose

No browser, no I/O, so the rules are easy to test:
- only answers with status `ok` are filled; `skip` items stay blank;
- the résumé field gets the **tailored** file, and nothing else is uploaded;
- phone and the city field get their own kinds (a country picker, geocoded suggestions);
- self-identification the form does not require is `voluntary`: failing to fill it is a warning, never a reason to stop.

## Where it sits

Called by `fill_form` in [[apply-nodes]] and by `_fill_and_click` in [[apply-submit]] (`form_plan`), by `prepare` in [[apply-nodes]] (`packet_form`), and by `channels.target` in [[pkg-apply-channels]] (`calling_code`). Uses `RESUME` from [[answers-resolvers]] and the `FieldPlan` type from [[apply-channels-greenhouse]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `KINDS` | const | plan kinds passed through as they are: text, textarea, select, multiselect, date (anything else becomes `text`) |
| `AUTOFILL_RE` | const | "Autofill from resume" / "Auto-fill with your CV" boxes (Ashby, Lever): never the résumé field |
| `PLAIN_RESUME_RE` | const | a label that is just "Resume" / "CV" / "Resume/CV" |
| `resume_target(answers)` | function | the ONE file field that gets the tailored résumé |
| `form_plan(answers, resume_file)` | function | list of `FieldPlan` (id, label, kind, value, required, voluntary, source) |
| `calling_code(phone, phone_e164)` | function | the country calling code as the difference between the E.164 and national numbers; `""` if it can't be told |
| `packet_form(form)` | function | the part of the fill report the packet (and its hash) covers |

## How it works

**`resume_target`**: on Greenhouse (answers not `from_page`) the field named `resume`, if answered with the résumé. On page-read forms: among `ok` file items answered `RESUME`, drop autofill boxes, then rank by (required before optional, a plain "Resume"/"CV" label before others, page order) and take the best.

**`form_plan`** walks the answer items in order:
- not `ok` → skipped;
- `file` → included only if the value is `RESUME`, a file exists and the id is the `resume_target`; the value becomes the PDF path (cover letters and other uploads stay empty);
- id `phone` → kind `phone`; kind or id `location` → kind `location`; unknown kinds → `text`;
- `voluntary` = section `eeo` and not required.

**`packet_form`** keeps `status`, `reason`, `url`, `read_by`, `screenshot` and, when fields exist, each field's `label`, `wanted`, `got`, `ok`, plus `problems` and `warnings`. That is what you approve, and [[apply-submit]]'s `compare_readback` later compares a fresh refill against it.

## Design decisions

- [[ADR-029-greenhouse-dry-run-fill]] — plan from approved answers, everything read back, the form in the packet.
- [[ADR-032-portal-forms-read-from-the-page]] — the same plan works by field key on other ATS.
- [[ADR-020-approval-binding]] — what the hash covers.

## Concepts used

[[Read-back]] · [[Approval packet hash]] · [[Field key]] · [[Fail closed]]

## Libraries

[[lib-python-stdlib]]

## Config and data

[[data-facts]] (identity phone numbers, via `calling_code`)

## Tests

[[Test suite#test_form_rules.py]] · [[Test suite#test_application_form.py]] · [[Test suite#test_portal_flow.py]]

## Gotchas

- The résumé field used to be "the first file field": on an Ashby form that was the optional "Autofill from resume" box, the required Resume field stayed empty, and the submit was refused. Hence `resume_target`'s ranking.
- Only one upload ever happens per form, whatever the answers say.

## Related

[[pkg-apply]] · [[apply-nodes]] · [[apply-submit]] · [[apply-channels-greenhouse]] · [[apply-channels-portal]] · [[answers-resolvers]] · [[Ch12-browser-nodes]]
