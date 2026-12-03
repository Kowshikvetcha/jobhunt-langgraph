---
type: module
tags: [jobhunt/module, jobhunt/triage, jobhunt/rules]
source: src/jobhunt/triage/rules.py
milestone: M2
aliases: [triage/rules.py, jobhunt.triage.rules, GateConfig, gate, title_gate, classify_work_mode, required_years, score_stack]
---
# triage-rules

> The deterministic gates of triage: title, location/country/sponsorship, work mode, years of experience, keyword stack score, staffing employers and leadership titles. No model calls; every decision carries evidence a human can audit.

## Purpose
The free first stage of the [[Rules-first funnel]]. Ported from the old repo's rules with one
generalisation: the old code hard-coded one country as home; here "home" comes from
`[triage.gates] home_names` / `home_places`, and with no home configured the country gates are simply
off ([[ADR-017-home-country-gates]], [[Home-country gates]]).

## Where it sits
- Called by [[triage-nodes]]: `title_gate` in `select_jobs`; `gather_evidence` + `gate` in `apply_rules`.
- `GateConfig` is reused by [[answers-resolvers]] and [[answers-nodes]] (jurisdiction / work-authorisation questions); `COUNTRY_NAMES` by [[answers-bank]]; `required_years` is exercised in Naukri tests.
- Reads `TriageGates` / `TriageSettings` from [[core-settings]].

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `STRONG_REMOTE`, `STRONG_ONSITE`, `WEAK_REMOTE`, `WEAK_ONSITE`, `NEGATED_REMOTE` | regex lists | work-mode signals |
| `REMOTE_ONLY_SOURCES` | set | `remotive`, `remoteok`, `jobicy` (feeds that list remote jobs only) |
| `classify_work_mode(jd, location)` | function | `(remote / onsite / unknown, evidence)` |
| `required_years(jd)` | function | strictest stated requirement `(min, max, evidence)` |
| `score_stack(jd, gates)` | function | keyword score 0..10 + matched terms |
| `COUNTRY_NAMES`, `ABBREVIATIONS` | consts | explicit country list (never a substring test) and capital-only abbreviations |
| `SPONSOR_REFUSED_RE`, `SPONSOR_OFFERED_RE`, `sponsorship_evidence(jd)` | regex, function | `refused / offered / silent` per sentence; any refusal wins |
| `GateConfig` | frozen dataclass | `TriageGates` compiled once per run (all regexes) + `version` (hash of all `[triage]` settings) + location helpers |
| `Evidence`, `gather_evidence(job, cfg)` | dataclass, function | work mode, years, stack score with their evidence |
| `GateResult`, `Verdict` | dataclass, literal | `pass / skip / needs_me`, primary code, reasons |
| `NEEDS_ME_PRECEDENCE` | list | which needs_me code is primary when several apply |
| `title_gate(title, cfg)` | function | the cheap first check; `None` = passes |
| `_presumed_onsite`, `_jd_eligibility` | helpers | presume on-site? does the JD restrict a vague location to other countries? |
| `gate(job, ev, cfg)` | function | the full gate (below) |

## The gates, in order (`gate`)
Hard reasons come first and each returns **skip**, so a job reaches needs_me only if it would otherwise pass.

| # | Check | Outcome code |
|---|---|---|
| 1 | title matches none of `title_include` | skip `title_not_target` |
| 2 | title matches `title_exclude` | skip `title_excluded` |
| 3 | *(country gates)* remote location names a foreign country or foreign place, not home: JD refuses sponsorship / says nothing / offers it | skip `foreign_no_sponsorship` / skip `remote_foreign` / needs_me `sponsorship_offered_foreign` |
| 4 | *(country gates)* non-remote location names a foreign country/place, not home | skip `foreign_onsite_location` |
| 5 | *(country gates)* location is neither a home place, an on-site-OK place, nor remote/home words | skip `location_ineligible` |
| 6 | *(country gates)* vague location, JD names only foreign countries: refusal / otherwise | skip `remote_foreign_jd` / needs_me `jd_foreign_only` |
| 7 | `remote_required` and work mode onsite, outside `onsite_ok_places` | skip `onsite_city_out_of_scope` (or `onsite_workmode` with no list) |
| 8 | `max_years` set and required minimum exceeds it | skip `years_exceed` |
| 9 | stack score below `min_stack_score` | skip `score_below_floor` |
| 10 | staffing employer, `remote_required`, `services_policy = "skip"` | skip `staffing_employer` |
| 11 | `remote_required`, work mode unknown: conflicting signals / presumed on-site (home city named, no remote signal, not a remote-only source, `workmode_default = presume_onsite`) outside OK places / otherwise | needs_me `workmode_conflict` / skip `workmode_presumed_onsite` / needs_me `workmode_unclear` |
| 12 | staffing employer and `services_policy = "needs_me"` | needs_me `staffing_employer` |
| 13 | title matches `title_leadership` | needs_me `leadership_title` |
| — | nothing above | pass `pass` (notes kept as reasons) |

Precedence for needs_me: `workmode_conflict` > `sponsorship_offered_foreign` > `jd_foreign_only` > `workmode_unclear` > `staffing_employer` > `leadership_title`.

## Evidence functions
- **Work mode:** a location field saying remote is strongest; strong statements beat bare tokens; contradictory strong signals give `unknown` with a "both remote and onsite language" snippet (an on-site application by mistake is a wasted application); negations ("not a remote role") cancel remote matches.
- **Years:** ranges, `N+` and "minimum/at least N" forms; a plain "N years" counts only with an experience word within 4 words in the same sentence; the highest minimum wins.
- **Stack score:** `score_base + Σ weights − Σ negative_weights` for whole-term matches (`rag` never hits `storage`, `java` never hits `javascript`), clamped to 0..10.

## Design decisions
[[ADR-014-rules-first-llm-facts]] · [[ADR-017-home-country-gates]]

## Concepts used
[[Rules-first funnel]] · [[Home-country gates]] · [[Errors as data]]

## Libraries
[[lib-python-stdlib]] (`re`, `hashlib`, `dataclasses`).

## Config and data
`[triage.gates]` in [[config-settings]] (neutral defaults) and [[data-preferences]] (your values): `title_include/exclude/leadership`, `max_years`, `remote_required`, `home_names`, `home_places`, `remote_words`, `onsite_ok_places`, `foreign_place_patterns`, `workmode_default`, `staffing_patterns`, `services_policy`, `score_base`, `min_stack_score`, `weights`, `negative_weights`.

## Tests
[[Test suite#test_triage_rules.py]] · [[Test suite#test_answers_resolvers.py]] · [[Test suite#test_answers_dates.py]] · [[Test suite#test_naukri_source.py]]

## Gotchas
- Porting found two old bugs, both fixed with tests: "this is not a remote role" counted as *remote*, and a remote location naming a foreign **city** passed (only countries were checked).
- Abbreviations like "US" are ambiguous in running text ("tell us"): capitals only, except in short location fields; a bare "US" is ignored inside JDs.
- `GateConfig.version` hashes the whole `[triage]` section (gates **and** LLM thresholds): any settings change re-triages decided jobs; cached LLM answers make that cheap.

## Related
[[triage-nodes]] · [[triage-verdict]] · [[pkg-triage]] · [[Home-country gates]] · [[ADR-017-home-country-gates]] · [[Ch05-llm-nodes]] · [[Where to change things]]
