---
type: config
tags: [jobhunt/config, jobhunt/answers]
source: src/jobhunt/answers/facts.py, samples/facts.example.toml
milestone: M4
aliases: [facts.toml, data/facts.toml]
---

# data-facts

> **`data/facts.toml` — your confirmed facts for application forms. Rules answer from these and nothing else; a missing fact is asked, never guessed. Never sent to an LLM.**

Template: `samples/facts.example.toml` (a fictional person). Parsed by `load_facts()` into the pydantic model
`Facts` in [[answers-facts]]; a missing file gives empty facts (every rule then asks you).

## Schema

| Table | Keys | Used for |
|---|---|---|
| `[identity]` | `first_name`, `last_name`, `full_name`, `preferred_name`, `email`, `phone` (as typed in forms), `phone_e164`, `city`, `state`, `country`, `location`, `linkedin`, `github`, `website` | contact fields; `country` also for phone-country dropdowns |
| `[work]` | `years_experience`, `currently_working`, `current_company`, `current_title`, `notice_days`, `available_days`, `last_working_days`, `employers` (list), `us_hours`, `relocate_yes` / `relocate_no` (lists of places), `certifications` (list) | experience, notice, availability-date and LWD questions (dates computed from today, see [[answers-dates]]), relocation, certification questions |
| `[work_authorization.home]` / `[.foreign]` | `authorized`, `sponsorship` ("Yes"/"No") | work-permit questions; "home" = `[triage.gates] home_names` |
| `[salary]` | `current`, `expected_home`, `expected_foreign`, `home_currency`, `foreign_currency` | salary questions (sensitive) |
| `[eeo]` | `mode` (`decline` default / `answer`), `gender`, `race`, `veteran`, `disability`, `hispanic` | self-identification questions |
| `[skills]` | `unlisted_years` (`""` = ask) and `[skills.years]` `{skill = "n"}` | per-skill years questions |

All values are strings (as you would type them), lists where noted.

## Who reads it

- [[answers-resolvers]] — the rules: each returns `Resolved(answer, source)` or `Ask(reason, category, sensitive)` ("no expected salary for this currency/country in data/facts.toml", ...).
- [[answers-nodes]], [[apply-nodes]], [[apply-submit]] (Naukri drawer answers: approved answers, rules over facts, saved answers — never an LLM).
- [[tailor-nodes]] — your name for the résumé file stem.
- [[cli]] `doctor` — counts filled facts.

## Privacy

List the private ones (name, email, phone, salary) in [[data-private-values]] too, so traces mask them
([[Facts file]], [[ADR-022-facts-and-sensitive-answers]]).

## Related

- [[Facts file]]
- [[answers-facts]]
- [[answers-resolvers]]
- [[ADR-022-facts-and-sensitive-answers]]
- [[Answers (subgraph)]]
- [[data-folder]]
