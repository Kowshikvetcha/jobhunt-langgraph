---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook]
source: src/jobhunt/runner.py, config/settings.toml
milestone: M9
aliases: [Morning run]
---

# Runbook - daily run

> **Run the whole pipeline once — discover, triage, continue, apply, requests, track — and see what needs you. It never submits.**

## Steps

1. If Naukri is enabled, the run starts the automation Chrome itself (`[runner] chrome_command`); otherwise nothing to prepare.
2. `jobhunt run` — or only some steps: `jobhunt run --step discover --step triage`.
3. Watch the output; each step has a time limit (`[runner.step_minutes]`).
4. Read the toast or `jobhunt pending` (or the console's Overview).
5. Work through the pauses: [[Runbook - review and approve]].
6. Check the result: exit code 0 = clean, 1 = a step had a problem (see `state/run_status.json`).

## What each step does

| Step | Effect | Limit |
|---|---|---|
| discover | new postings, board health | 45 min |
| triage | verdicts (cached LLM) | 30 min |
| continue | resumes stopped threads, no submit | 30 min |
| apply | new attempts up to the caps (portal 10, Naukri 5 a day) | 90 min |
| requests | console requests queued while busy | 30 min |
| track | Gmail replies (skipped without Gmail) | 15 min |

## Safety notes

- `[runner] mode` is `dry_run` by default. Even in `live` mode the runner gives no submit permission: sending needs your approval ([[Permission in context]]).
- A second run while one is going is refused (`state/runner.lock`). Delete the lock only if no run is alive.
- A failing step does not stop later steps; fix and re-run just that step.

## Related

- [[Daily run]]
- [[CLI reference#jobhunt run]]
- [[Runbook - scheduling]]
- [[Run status files]]
- [[Runbook - troubleshooting]]
- [[Operations MOC]]
