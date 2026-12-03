---
type: storage
tags: [jobhunt/storage, jobhunt/runner]
source: src/jobhunt/runner.py, src/jobhunt/core/browser.py, scripts/jobhunt_daily.cmd
milestone: M9
aliases: [run_status.json, run_history.jsonl, runner.lock, browser.lock, state/logs]
---

# Run status files

> **Small files in `state/` that say what the daily run did, and the locks that keep processes from colliding.**

## Files

| File | Written by | Read by | What |
|---|---|---|---|
| `state/run_status.json` | [[runner]] | [[web-app]] (home page), `jobhunt run` summary, [[script-jobhunt-daily-cmd]] exit code | the last run: `started`, `steps` (name, status ok/skipped/failed/timeout, seconds, detail, problems), `problems`, `waiting` counts, `ok` |
| `state/run_history.jsonl` | [[runner]] | [[web-app]] (last 20) | one JSON line per run; the last 60 kept (`HISTORY_KEEP`) |
| `state/runner.lock` | `FileLock` in [[runner]] | — | one `jobhunt run` at a time (`RunnerBusy` otherwise) |
| `state/browser.lock` | `FileLock` in [[core-browser]] | — | one process drives the form browser at a time; waits `[browser] lock_timeout_seconds` |
| `state/logs/run_<date>.log` | [[script-jobhunt-daily-cmd]] | you | stdout/stderr of the scheduled run, one file per day |

Paths come from `Paths.run_status`, `run_history`, `runner_lock`, `browser_lock` ([[core-settings]]).

## Design points

- **The result is data** — like discover's source health, a failed step is a recorded row, not a crash ([[Errors as data]], [[ADR-039-daily-runner]]).
- `run_status.json` is written to a `.tmp` file and then `replace`d: the console never reads half a file.
- Locks are OS file locks (`msvcrt.locking` on Windows, `fcntl.flock` elsewhere): if a process dies, the OS releases the lock — no stale lock files to delete.
- A Windows toast summarises problems and waiting decisions ([[core-notify]], [[script-notify]]).

## Related

- [[Daily run]]
- [[runner]]
- [[ADR-039-daily-runner]]
- [[Runbook - daily run]]
- [[Runbook - scheduling]]
- [[core-browser]]
- [[Storage MOC]]
