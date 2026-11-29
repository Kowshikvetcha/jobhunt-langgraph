# ADR-017: Gates take a configurable home country; personal tuning lives in data/preferences.toml

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M2

## Context
The old `jh/rules.py` hard-coded one country as the candidate's home (a
country-name check and a regex of that country's cities), and its title rules,
skill weights, cities and years cap sat in code. In a public repo, code must be
neutral, and the person's tuning must stay private.

## Options considered
1. **Port as is.** One person's country would be baked into public code.
2. **Strip the country logic.** Loses the checks that remove most irrelevant postings (802 foreign on-site and 289 foreign-remote jobs on the first run).
3. **Generalise:** a `home_names` / `home_places` setting. The country list includes every country, and "foreign" means "not home". Abbreviations such as "US" are dropped when they stand for home. With no home configured, the country gates are off.

## Decision
Option 3. All gate tuning sits in `[triage.gates]`:
- `config/settings.toml` holds neutral defaults (generic titles, no country, no years cap, no weights).
- The user's real values were ported from the old `jh/config.py` and `data/staffing_employers.json` into `data/preferences.toml` (gitignored), with the same behaviour as the old system.

Two behaviour changes, both found while porting, both covered by tests:
- A negated phrase ("not a remote role") no longer counts as a remote signal.
- A remote location naming a foreign *city* ("San Francisco, Remote") gets the same sponsorship check as one naming a foreign country. The user's list gained 68 foreign tech hubs.

## Consequences
- The verdict stamp includes the settings, so editing preferences re-checks every job automatically. Rules are free and LLM answers come from the cache (ADR-015).
- Anyone cloning the repo sets their own `home_names` and lists; the defaults never encode one person's situation.

## Links
- `src/jobhunt/triage/rules.py`, `config/settings.toml` `[triage.gates]`
- `tests/test_triage_rules.py`
