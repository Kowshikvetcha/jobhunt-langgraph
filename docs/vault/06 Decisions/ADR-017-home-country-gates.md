---
type: adr
tags: [jobhunt/adr, jobhunt/triage]
source: docs/decisions/ADR-017-home-country-gates.md
milestone: M2
aliases: [ADR-017, "ADR 017", Home country gates decision]
---

# ADR-017: Gates take a configurable home country; personal tuning lives in `data/preferences.toml`

> **The old hard-coded home-country checks became `home_names` / `home_places` settings in `[triage.gates]`; public config holds neutral defaults (no country, no weights), the owner's tuning lives in gitignored preferences.**

## Status
Accepted · **M2** · 2026-11-29

## Context
- The old `jh/rules.py` hard-coded one country as home (a country-name check, a regex of its cities), and title rules, skill weights, cities and a years cap sat in code.
- In a public repo code must be neutral and a person's tuning private.

## Decision
- **Generalise:** a `home_names` / `home_places` setting; the country list covers every country; "foreign" means "not home"; abbreviations like "US" are dropped when they stand for home. No home configured → country gates off.
- All gate tuning sits in `[triage.gates]`: `config/settings.toml` holds neutral defaults (generic titles, no country, no years cap, no weights); the owner's real values were ported into `data/preferences.toml` (gitignored) with the old behaviour.
- Two behaviour changes found while porting, both covered by tests:
  - a negated phrase ("not a remote role") no longer counts as a remote signal;
  - a remote location naming a foreign **city** gets the same sponsorship check as one naming a foreign country (the owner's list gained 68 foreign tech hubs).

## Alternatives considered
| Option | Verdict |
|---|---|
| Port as is | one person's country baked into public code |
| Strip the country logic | loses the checks that remove most irrelevant postings (802 foreign on-site and 289 foreign-remote jobs on the first run) |
| **Generalise to a configurable home** (chosen) | neutral code, private tuning |

## Consequences / trade-offs
- The verdict stamp includes the settings, so editing preferences re-checks every job automatically (rules are free, LLM answers come from the cache).
- Anyone cloning the repo sets their own home and lists; defaults encode nobody's situation.

## Where in the code
- [[triage-rules]] — the gates, negation handling, foreign-city check
- [[core-settings]] — `[triage.gates]` model and `deep_merge`
- [[config-settings]] · [[data-preferences]]
- [[Test suite#test_triage_rules.py]]

## Concepts
- [[Home-country gates]] — the idea
- [[Rules-first funnel]] — where the gates sit
- [[CachePolicy]] — why re-checking is free

## Related ADRs
- [[ADR-006-personal-data]] — config vs data overrides
- [[ADR-014-rules-first-llm-facts]] — the funnel these gates start
- [[ADR-015-llm-cache]] — cached LLM answers on re-check

## Related
- [[Decisions MOC]]
- [[Ch05-llm-nodes]]
- [[Triage (graph)]]
- [[Where to change things]]
