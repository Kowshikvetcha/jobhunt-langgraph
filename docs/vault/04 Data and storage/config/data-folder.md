---
type: config
tags: [jobhunt/config, jobhunt/privacy]
source: src/jobhunt/core/setup.py, src/jobhunt/core/settings.py, .gitignore
milestone: M0
aliases: [data/, data folder]
---

# data-folder

> **`data/` — your personal inputs. Gitignored, never committed, never opened by these notes: described here only from code and the `samples/` templates.**

## Files

| File | Note | Template | Read by | Since |
|---|---|---|---|---|
| `preferences.toml` | [[data-preferences]] | — (keys of [[config-settings]]) | [[core-settings]] | M0 |
| `models.toml` | [[config-models]] (override) | — | [[core-settings]] | M0 |
| `private_values.txt` | [[data-private-values]] | `samples/private_values.example.txt` | [[core-pii]], [[core-tracing]], `scripts/pii_guard.py` | M0 |
| `boards.json` | [[data-boards]] | `samples/boards.example.json` | [[discover-registry]] | M1 |
| `profile.md` | [[data-profile]] | `samples/profile.example.md` | [[triage-profile]], [[answers-nodes]] | M2 |
| `facts.toml` | [[data-facts]] | `samples/facts.example.toml` | [[answers-facts]], [[answers-resolvers]], [[tailor-nodes]] | M4 |
| `resume_source.md` | [[data-resume-source]] | `samples/resume.example.md` | [[tailor-resume]] | M5 |
| `projects.json` | [[data-projects]] | `samples/projects.example.json` | [[tailor-select]] via [[tailor-nodes]] | M5 |
| `gmail_client.json`, `gmail_token.json` | [[data-gmail-credentials]] | — (from Google Cloud / `jobhunt gmail-login`) | [[core-gmail]] | M6b / M8 |

Paths are properties of `Paths` in [[core-settings]] (`paths.facts`, `paths.profile`, ...).

## Created by `jobhunt init`

`init_project()` in [[core-setup]] creates `data/` and `state/`, copies `.env.example` → `.env`, and copies each
template from [[samples-folder]] — **never overwriting** an existing file, so it is safe to re-run. The private
values file is made from the example's comments only (value lines dropped), so nothing needs deleting.

## Rules

- Personal data in `data/`, program output in `state/`, neutral defaults in `config/` ([[ADR-006-personal-data]]).
- What leaves the machine is minimised: the profile and résumé are masked with private values before any LLM call; facts never go to an LLM ([[Profile minimisation]], [[ADR-022-facts-and-sensitive-answers]]).
- `jobhunt doctor` reports which of these files exist and are valid ([[CLI reference#jobhunt doctor]]).

## Related

- [[samples-folder]]
- [[core-setup]]
- [[Privacy model]]
- [[ADR-006-personal-data]]
- [[Runbook - first-time setup]]
- [[Storage MOC]]
