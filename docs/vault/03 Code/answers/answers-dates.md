---
type: module
tags: [jobhunt/module, jobhunt/answers]
source: src/jobhunt/answers/dates.py
aliases: [answers/dates.py, jobhunt.answers.dates, to_date, format_date]
---

# answers-dates

> **Date answers: absolute ("8 Dec 2026") or relative to the day the form is filled ("in 7 days", "next week"), never guessed.**

## Purpose

Added after M10, while going live (a masked "Date Available" field on a Workable form). A relative answer is kept as written and turned into a date only when the form is **filled**, in the field's own format, so an answer approved on Monday and sent on Wednesday still means "a week from the day it goes out". Ambiguous input is refused: a numeric date that could be day-first or month-first is asked again.

## Where it sits

Used by [[answers-nodes]] (`_finalize`, `_validate`, `HINT` in error messages), [[answers-resolvers]] (last working day) and [[apply-channels-portal]] (`to_date` + `format_date` when writing a date field).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `HINT` | const | the accepted formats, shown when an answer is not a date |
| `to_date(text, today)` | function | the date an answer means, or None; ", a weekday" moves a weekend result back to Friday |
| `_absolute` | helper | ISO, "8 Dec 2026", "Dec 8, 2026", numeric dates only when one reading is possible |
| `_relative` | helper | today / now / immediately / asap, tomorrow, "next week|month", "N days|weeks|months" (digits or words) |
| `last_weekday(d)` | function | `d`, or the Friday before a weekend |
| `add_months(d, n)` | function | calendar months, day clamped to the month's end |
| `format_date(d, fmt)` | function | `d` in a placeholder format ("MM/DD/YYYY", "dd-mm-yyyy"); ISO when unknown |

## Design decisions

[[ADR-032-portal-forms-read-from-the-page]] · [[ADR-022-facts-and-sensitive-answers]]

## Concepts used

[[Fail closed]] · [[Read-back]]

## Libraries

[[lib-python-stdlib]]

## Tests

[[Test suite#test_answers_dates.py]]

## Gotchas

- Masked date pickers drop a pasted value; the filler types the formatted date key by key (see [[apply-channels-portal]]).
- A saved relative answer stays valid across forms; a computed absolute date would go stale in the bank.

## Related

[[pkg-answers]] · [[answers-resolvers]] · [[answers-nodes]] · [[apply-channels-portal]] · [[Ch14-agents]]
