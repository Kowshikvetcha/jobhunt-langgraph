---
type: module
tags: [jobhunt/module, jobhunt/answers, jobhunt/config]
source: src/jobhunt/answers/facts.py
milestone: M4
aliases: [answers/facts.py, jobhunt.answers.facts, Facts, load_facts]
---

# answers-facts

> **The typed model of your confirmed facts (`data/facts.toml`), the only source rules answer from.**

## Purpose

Rules answer from these facts and nothing else: no rule guesses a missing fact, the question goes to you instead. The file is gitignored (template `samples/facts.example.toml`); values listed in `data/private_values.txt` are masked in traces; facts never go into an LLM prompt.

## Where it sits

Loaded by [[answers-nodes]] (`facts_for`, cached by file time), [[apply-nodes]] and [[apply-submit]] (fill options, phone), [[tailor-nodes]] (name for the résumé file), [[cli]] and [[core-setup]]. Read by [[answers-resolvers]].

## Schema (field names only)

| Model | Fields | Used for |
|---|---|---|
| `Identity` | first/last/full/preferred name, email, phone (national), phone_e164, city, state, country, location, linkedin, github, website | identity questions, phone country code, file name |
| `Work` | years_experience, currently_working, current_company, current_title, notice_days, available_days, last_working_days, employers, us_hours, relocate_yes, relocate_no, certifications | years, notice and dates, current job, Naukri screeners |
| `Authorization` / `WorkAuthorization` | authorized, sponsorship — for `home` and `foreign` | legal questions by jurisdiction |
| `Salary` | current, expected_home, expected_foreign, home_currency, foreign_currency | pay questions (exactly one fact each) |
| `EEO` | mode (`answer` \| `decline`, default decline), gender, race, veteran, disability, hispanic | self-identification |
| `Skills` | years (per-skill overrides), unlisted_years | skill-years questions |
| `Facts` | the six sections above | root model |

`load_facts(path)` returns empty defaults when the file is missing; otherwise `Facts(**tomllib.load(...))`.

## Design decisions

[[ADR-022-facts-and-sensitive-answers]] · [[ADR-006-personal-data]] · [[ADR-016-profile-minimisation]]

## Concepts used

[[Facts file]] · [[Rules-first funnel]] · [[Home-country gates]] · [[Fail closed]]

## Libraries

[[lib-pydantic]] · [[lib-python-stdlib]]

## Config and data

[[data-facts]] · [[data-private-values]] · [[samples-folder]]

## Tests

[[Test suite#test_answers_resolvers.py]] · [[Test suite#test_setup.py]]

## Gotchas

- An empty string means "not set": the matching question is asked, never filled with a default.
- Skill years default to total experience when the skill is on your profile, unless `skills.years` says otherwise: keep that table current.

## Related

[[pkg-answers]] · [[answers-resolvers]] · [[answers-nodes]] · [[data-facts]] · [[Privacy model]] · [[Ch09-store-memory]]
