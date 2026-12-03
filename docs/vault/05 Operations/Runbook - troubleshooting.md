---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook]
source: src/jobhunt/cli.py, src/jobhunt/core/setup.py
milestone: M9
aliases: [Troubleshooting, Fixes]
---

# Runbook - troubleshooting

> **Symptom → cause → fix for the problems you are most likely to meet. Always start with `jobhunt doctor`.**

| Symptom | Likely cause | Fix |
|---|---|---|
| a board shows `error`/`not_found` | board moved or renamed | `jobhunt boards`; fix or remove it in `data/boards.json` ([[Source health]]) |
| triage leaves jobs `pending` (`budget_exhausted`) | daily LLM cap hit | `jobhunt budget`; wait for tomorrow or raise `[budget] daily_usd_cap` |
| triage verdicts look stale | rules/profile/prompt changed | `jobhunt triage --retriage` (cache makes it cheap) |
| `run` says busy | another run holds `state/runner.lock` | wait; remove the lock only if no run is alive |
| console/CLI says thread busy | lease held by another process | wait up to 15 min or `jobhunt continue APP` after ([[Leases]]) |
| a thread stopped mid-way | crash or timeout | `jobhunt continue APP` |
| read-back mismatch / form refused | page changed or a hidden field | `jobhunt review APP --open`; set `[browser] headless = false`; the failure snapshot shows the page |
| portal form → handoff | account/captcha or unreadable form | apply by hand, then `jobhunt done APP applied` |
| submit unconfirmed | no confirmation, code or receipt | check your inbox; `jobhunt sent APP confirmed\|not_sent` |
| "gmail" red in doctor | token expired (7 days while Testing) | `jobhunt gmail-login`; publish the OAuth app ([[Runbook - Gmail login]]) |
| Naukri scan finds nothing / times out | logged out in the automation Chrome | log in in that Chrome (CDP :9222) and re-run discover |
| browser errors under `langgraph dev` | Selector loop on Windows | run from the CLI ([[ADR-005-async-first]]) |
| answers not reused | similarity below `bank_min_score` 0.85 | `jobhunt answers list --search`; add the wording with `answers add` |
| commit blocked | PII guard found a private value | remove it from the change ([[Pre-commit and PII guard]]) |

## Safety notes

- Never delete an `attempts` row to "retry" a send — that is what at-most-once protects against.
- Don't paste logs or snapshots publicly: they can contain your data.

## Related

- [[Runbook - Studio and debugging]]
- [[CLI reference#jobhunt doctor]]
- [[Errors as data]]
- [[Safety model]]
- [[Operations MOC]]
