---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/triage]
source: src/jobhunt/triage/rules.py, config/settings.toml
milestone: M2
aliases: [GateConfig, home_names, home_places, country gates, sponsorship check]
---
# Home-country gates

> **In one sentence:** triage's location rules take a configurable home country (`home_names`, `home_places`): "foreign" means "not home", foreign on-site or foreign-remote roles are dropped unless they offer sponsorship, and with no home configured the country gates are off.

## Why it matters here
The old rules hard-coded one person's country in code. In a public repo code must be neutral and personal tuning private — yet these gates removed most irrelevant postings on the first run ([[ADR-017-home-country-gates]]).

## How jobhunt uses it
- `GateConfig.from_settings(triage)` in [[triage-rules]] compiles `[triage.gates]` once per run: home name/place regexes, every other country (full names and abbreviations), staffing employers; `country_gates` is false without `home_names`.
- `sponsorship_evidence(jd)` reads "no sponsorship" vs "visa sponsorship offered" phrases; `gate(job, evidence, cfg)` applies them.
- `config/settings.toml` holds neutral defaults; your real values live in [[data-preferences]] ([[config-settings]]).
- The answers resolvers reuse `GateConfig` for jurisdiction-specific legal and pay questions ([[answers-resolvers]]).

## The shape
```python
home = {n.strip().lower() for n in g.home_names if n.strip()}
foreign = [c for c in COUNTRY_NAMES if c not in home]
abbrs = [a for a, country in ABBREVIATIONS.items() if country not in home]
```

## Gotchas
- A negated phrase ("not a remote role") no longer counts as remote.
- A remote location naming a foreign **city** ("San Francisco, Remote") gets the same sponsorship check as a foreign country.
- Editing the gates changes the verdict stamp and re-checks every job (LLM answers come from the cache).

## Learn more
[[Ch05-llm-nodes]] · [[ADR-017-home-country-gates]] · [[Test suite#test_triage_rules.py]]

## Related
[[Rules-first funnel]] · [[Prompt version]] · [[Triage (graph)]] · [[data-preferences]]
