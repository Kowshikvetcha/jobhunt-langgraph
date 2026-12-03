---
type: module
tags: [jobhunt/module, jobhunt/answers]
source: src/jobhunt/answers/questions.py
milestone: M4
aliases: [answers/questions.py, jobhunt.answers.questions, Question, fetch_questions, parse_greenhouse]
---

# answers-questions

> **Which questions does an application form ask? From Greenhouse's public API, or standard questions when nothing better exists.**

## Purpose

Greenhouse publishes each posting's form (`.../jobs/<id>?questions=true`): standard fields, custom screening questions, the city field (`location_questions`) and voluntary self-identification (`compliance` = US EEOC, `demographic_questions`). Other ATS forms are read from the page by `read_form` ([[apply-nodes]], [[apply-channels-portal]]); the answers subgraph then never calls `fetch_questions` for them. Without a reading they get the standard questions.

## Where it sits

`fetch_questions` is called by `collect_questions` in [[answers-nodes]]; `Question` is the shape used across [[answers-state]], [[answers-resolvers]], [[apply-channels-portal]] (`questions_from`) and [[apply-submit]] (Naukri drawer questions). HTTP through [[core-http]] and `get_json` / `BoardNotFound` from [[discover-sources-base]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `Kind` | Literal | text, textarea, select, multiselect, file, location (Greenhouse's geocoded city), date |
| `Question` | TypedDict | `id` (the form's field name or page key), `label`, `required`, `kind`, `options`, `section` (`standard` / `custom` / `eeo`), optional `decline_option` |
| `GH_TYPES` | const | Greenhouse field types → `Kind` |
| `STANDARD_IDS` | const | first/last/preferred name, email, phone, resume, cover_letter |
| `QUESTIONS_TTL` | const | 6 hours of HTTP cache |
| `parse_greenhouse(data)` | function | questions (first usable field of each), the location field, EEOC selects, demographic questions with their decline option |
| `standard_questions()` | function | first name, last name, email, phone, Resume/CV, LinkedIn (optional) |
| `fetch_questions(http, job)` | async | `(questions, where they came from)`; a gone posting → standard questions |

## Design decisions

[[ADR-023-answers-subgraph]] · [[ADR-029-greenhouse-dry-run-fill]] · [[ADR-010-http-client]]

## Concepts used

[[Errors as data]] · [[Rules-first funnel]]

## Libraries

[[lib-httpx]] · [[lib-python-stdlib]]

## Config and data

[[HTTP cache database]]

## Tests

[[Test suite#test_form_rules.py]] · [[Test suite#test_answers_flow.py]]

## Related

[[pkg-answers]] · [[answers-nodes]] · [[answers-state]] · [[apply-channels-greenhouse]] · [[apply-channels-portal]] · [[Ch10-subgraphs]]
