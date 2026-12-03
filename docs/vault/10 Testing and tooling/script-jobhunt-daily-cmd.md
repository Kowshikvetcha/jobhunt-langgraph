---
type: script
tags: [jobhunt/script, jobhunt/operations]
source: scripts/jobhunt_daily.cmd
milestone: M9
aliases: [jobhunt_daily.cmd, daily task, scheduled task]
---

# script-jobhunt-daily-cmd

> **`scripts/jobhunt_daily.cmd` is the batch file Windows Task Scheduler runs once a day: it starts `jobhunt run` with the project's own `.venv`, UTF-8 output, and appends everything to one log file per day.**

## What it does, line by line

1. `setlocal`, `set PYTHONUTF8=1` — UTF-8 for Python's I/O, so the log is not mangled by the console code page.
2. `cd /d "%~dp0.."` — moves to the repo root (the folder above `scripts\`), wherever the task starts.
3. Creates `state\logs` if missing.
4. Gets today's date as `yyyy-MM-dd` via a one-line PowerShell `Get-Date`.
5. Runs `.venv\Scripts\jobhunt.exe run >> state\logs\run_<date>.log 2>&1` — the console-script entry point from `[project.scripts]` ([[config-pyproject]]), never a system Python ([[ADR-004-own-environment]]).
6. `exit /b %ERRORLEVEL%` — the task's "Last Result" is `1` when the run had problems.

## How it gets scheduled

`jobhunt schedule` ([[CLI reference#jobhunt schedule]], in [[cli]]) builds the `schtasks` command pointing at this file:

| Option | Default | Effect |
|---|---|---|
| `--at` | `09:30` | time of day (`/SC DAILY /ST ...`) |
| `--name` | `jobhunt-daily` | task name (`/TN`) |
| `--install` | off | runs `schtasks /Create ... /IT /F /TR "<repo>\scripts\jobhunt_daily.cmd"` now |
| `--remove` | off | runs `schtasks /Delete /TN <name> /F` |

Without `--install`/`--remove` it only prints the command. `/IT` means the task runs only while you are logged on: the automation Chrome (attach mode) and the toast need your session. The command also reminds you to disable the old pipeline's task, which drives the same Chrome. Walkthrough: [[Runbook - scheduling]].

## What the run does and where it reports

- `jobhunt run` → [[runner]] `run_daily`: the steps from `[runner] steps` (`discover`, `triage`, `continue`, `apply`, `requests`, `track`), each recorded even if it fails or times out; it never submits ([[Daily run]], [[ADR-039-daily-runner]]).
- Writes `state/run_status.json` atomically ([[Run status files]]); the console reads it.
- Exit code 1 when any step had problems → the scheduled task's Last Result.
- At the end, a toast via [[script-notify]].

## Gotchas

- The log grows by appending: several runs on the same day land in the same file.
- The script assumes `uv sync` has created `.venv`; a fresh clone without it fails immediately (see [[Runbook - first-time setup]]).
- Only one run at a time: a second start while one is running fails with `RunnerBusy` (tested in [[Test suite#test_runner.py]]).

## Related

- [[Runbook - scheduling]]
- [[Daily run]]
- [[runner]]
- [[script-notify]]
- [[Run status files]]
- [[cli]]
- [[ADR-039-daily-runner]]
- [[lib-uv]]
