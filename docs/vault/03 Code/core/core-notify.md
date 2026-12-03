---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/runner]
source: src/jobhunt/core/notify.py
milestone: M9
aliases: [core/notify.py, jobhunt.core.notify, toast]
---

# core/notify.py

> **A Windows toast at the end of the daily run. Never raises; does nothing on other systems.**

## Purpose

Tells you on your own screen that the [[Daily run]] finished and what waits for you. On Windows it runs `scripts/notify.ps1` ([[script-notify]]), which uses plain PowerShell and the WinRT toast API with no extra module. The text holds counts and short reasons, never answers or résumé content.

## Where it sits

- **Used by:** [[runner]], at the end of a run (`asyncio.to_thread(notify.toast, root, title, body)`).
- **Calls:** `powershell.exe` with the repo's own script.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `toast(root, title, body)` | function | runs `scripts/notify.ps1 -Title -Body`; title cut to 120 characters, body to 400; 30 s timeout; returns True if PowerShell succeeded |

## How it works

1. Returns False at once if the OS is not Windows or the script is missing.
2. Runs PowerShell with `-NoProfile -ExecutionPolicy Bypass -File`, with no shell, capturing the output.
3. Returns False on `OSError` or `SubprocessError`, and otherwise `returncode == 0`.

## Design decisions

- [[ADR-039-daily-runner]] — the scheduled run tells you when it is done.

## Concepts used

[[Errors as data]] · [[Privacy model]]

## Libraries

[[lib-python-stdlib]] (`subprocess`, `os`)

## Config and data

`paths.root` from [[config-settings]] locates the script.

## Tests

[[Test suite#test_runner.py]] (the runner's notification step, with the toast replaced).

## Gotchas

- A notification must never fail the run, so every error becomes `False`.
- The script is a fixed program run without a shell, so the title and body cannot inject commands.

## Related

- [[runner]]
- [[script-notify]]
- [[Daily run]]
- [[Runbook - scheduling]]
- [[pkg-core]]
