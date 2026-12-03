---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook]
source: src/jobhunt/cli.py, scripts/jobhunt_daily.cmd
milestone: M9
aliases: [Windows task, Schedule the run]
---

# Runbook - scheduling

> **Have Windows Task Scheduler start the daily run every morning via `scripts\jobhunt_daily.cmd`.**

## Steps

1. Check a manual run works: `jobhunt run` ([[Runbook - daily run]]).
2. Preview: `jobhunt schedule --at 09:30` — prints the `schtasks /Create /TN jobhunt-daily /SC DAILY /ST 09:30 /IT /F /TR scripts\jobhunt_daily.cmd` command.
3. Install: `jobhunt schedule --at 09:30 --install` (`--name` to rename).
4. If an older pipeline had its own scheduled task, disable it so two runs don't compete.
5. Check next morning: the toast, `state\logs\run_YYYY-MM-DD.log`, the console's Daily run page.
6. Remove: `jobhunt schedule --remove`.

## What the script does

Sets `PYTHONUTF8=1`, runs `.venv\Scripts\jobhunt.exe run`, appends output to the day's log ([[script-jobhunt-daily-cmd]]).

## Safety notes

- `/IT` = runs only while you are logged on — needed for the toast and a visible browser.
- The scheduled run never submits; approvals stay with you.
- If the PC sleeps at the time, the run is skipped, not doubled.

## Related

- [[CLI reference#jobhunt schedule]]
- [[Daily run]]
- [[script-notify]]
- [[Run status files]]
- [[Operations MOC]]
