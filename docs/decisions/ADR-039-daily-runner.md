# ADR-039: The daily run is plain Python that calls the graphs, step by step

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M9

## Context
The pipeline should run every morning without you: fetch postings, triage
them, start the best applications within the day's caps (~10 portal + 5
Naukri), read replies, and tell you what needs you. The old pipeline did this
with a bash script (`scripts/daily_naukri.sh`): steps with time limits,
problems collected, a status JSON, a Windows toast, Chrome started if missing.
The plan (Architecture: "Daily runner") fixed the shape: plain async Python
that invokes graphs with their own thread ids, not one giant graph.

## Options considered
1. **One "daily" graph** with discover, triage, the applications and the
   tracker as subgraph nodes. An application's interrupt pauses its parent: the
   whole run would wait for your first decision; one checkpoint holds a day.
2. **A shell script** calling CLI commands (the old way). Works, but every
   step re-loads everything, and errors are parsed from text.
3. **A Python runner** calling the same graphs and driver functions as the CLI.

## Decision
Option 3, `jobhunt run` (`runner.run_daily`):
- Steps, in `[runner] steps` order: `discover` (Naukri only if the
  automation Chrome answers; `[runner] chrome_command` may start it, as the
  old script did), `triage`, `continue` (applications stopped on an error, from
  their checkpoint), `apply` (new threads for the best qualified jobs, per
  channel within `[caps]` minus what started today, in `[runner] mode`),
  `requests` (decisions queued in the console, ADR-040), `track` (if Gmail is configured).
- Each step under `asyncio.wait_for(step_minutes)`; a failure or timeout is
  recorded and the next step runs. A board that fails is health data; a site
  that needs you (login page, bot check) is a problem.
- One run at a time: `state/runner.lock` (the OS releases it if the process dies).
- Result: `state/run_status.json` (+ `run_history.jsonl`): steps, problems,
  what waits for you; a Windows toast for problems or waiting decisions; exit code 1 on problems.
- **Never submits**: no step passes submit permission (ADR-030); `continue`
  of a live submit stopped before its click waits for your `continue --submit`.
- Scheduling: `scripts/jobhunt_daily.cmd` (the project's `.venv`, UTF-8, a log
  per day) as a Windows task (`schtasks ... /IT`: only while you are logged
  on); `jobhunt schedule` prints the command (or installs it with `--install`).

## Consequences
- The CLI, the console and the run share one code path per action.
- A paused application costs nothing between runs: its thread waits on disk.
- The old `jobhunt-naukri-daily` task must be switched off before this one
  is installed: both would drive the same Chrome.

## Links
- `src/jobhunt/runner.py`, `src/jobhunt/core/notify.py`, `scripts/jobhunt_daily.cmd`, `scripts/notify.ps1`
- `tests/test_runner.py`, `docs/learn/16-serving-graphs.md`
- ADR-018 (thread per attempt), ADR-019 (leases), ADR-030, ADR-040
