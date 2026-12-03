---
type: adr
tags: [jobhunt/adr, jobhunt/serving]
source: docs/decisions/ADR-039-daily-runner.md
milestone: M9
aliases: [ADR-039, "ADR 039", Daily runner decision]
---

# ADR-039: The daily run is plain Python that calls the graphs, step by step

> **`jobhunt run` (`runner.run_daily`) runs discover → triage → continue → apply → requests → track, each under its own time limit, a failure recorded and the next step run; one run at a time; a status file and a toast; it never submits.**

## Status
Accepted · **M9** · 2026-11-30

## Context
- The pipeline should run every morning without you: fetch, triage, start the best applications within the day's caps (10 portal + 5 Naukri by default), read replies, tell you what needs you.
- The old pipeline used a bash script (steps with time limits, problems collected, a status JSON, a Windows toast, Chrome started if missing). The plan fixed the shape: plain async Python invoking graphs with their own thread ids.

## Decision
- Steps in `[runner] steps` order: `discover` (Naukri only if the automation Chrome answers; `chrome_command` may start it), `triage`, `continue` (applications stopped on an error), `apply` (new threads per channel within `[caps]` minus today's, in `[runner] mode`), `requests` (decisions queued in the console), `track` (if Gmail is configured).
- Each step under `asyncio.wait_for(step_minutes)`; a failure or timeout is recorded and the next step runs. A failing board is health data; a site that needs you is a problem.
- One run at a time: `state/runner.lock`.
- Result: `state/run_status.json` + `run_history.jsonl`; a toast for problems or waiting decisions; exit code 1 on problems.
- **Never submits:** no step passes submit permission.
- Scheduling: `scripts/jobhunt_daily.cmd` as a Windows task (runs only while you are logged on); `jobhunt schedule` prints or installs it.

## Alternatives considered
| Option | Verdict |
|---|---|
| One "daily" graph with subgraph nodes | an interrupt pauses the parent: the whole run would wait on your first decision |
| A shell script calling CLI commands | every step reloads everything; errors parsed from text |
| **A Python runner calling the same graphs and driver** (chosen) | one code path per action |

## Consequences / trade-offs
- CLI, console and runner share one code path per action.
- A paused application costs nothing between runs: its thread waits on disk.
- The old scheduled task must be off before this one is installed (both drive the same Chrome).

## Where in the code
- [[runner]] — `STEPS`, `_one`, `run_daily`, `chrome_ready`
- [[core-notify]] · [[script-notify]] · [[script-jobhunt-daily-cmd]]
- [[core-applications]] — `opened_today_by_channel`, `candidates`, the request queue
- [[Run status files]]
- [[Test suite#test_runner.py]]

## Concepts
- [[Leases]] · [[Resume requests queue]] · [[Permission in context]] · [[Threads]]

## Related ADRs
- [[ADR-018-thread-per-attempt]] · [[ADR-019-applications-table-leases]] · [[ADR-030-live-submit-protocol]] · [[ADR-040-web-console]]

## Related
- [[Decisions MOC]]
- [[Ch16-serving-graphs]]
- [[Daily run]]
- [[Runbook - daily run]]
- [[Runbook - scheduling]]
