---
type: script
tags: [jobhunt/script, jobhunt/operations]
source: scripts/notify.ps1, src/jobhunt/core/notify.py
milestone: M9
aliases: [notify.ps1, toast, Windows notification]
---

# script-notify

> **`scripts/notify.ps1` shows a Windows toast notification with a title and a body, using only built-in PowerShell and the WinRT toast API. The daily run calls it at the end to tell you about problems or decisions waiting for you.**

## What it does

- Parameters: `-Title` (default `"jobhunt"`) and `-Body`.
- Loads the WinRT types `Windows.UI.Notifications.ToastNotificationManager` and `Windows.Data.Xml.Dom.XmlDocument` (no extra module to install).
- Builds a `ToastGeneric` XML with two `<text>` lines; both strings are escaped with `SecurityElement.Escape`, so text from a job title cannot break the XML.
- Shows it under PowerShell's own AppUserModelID (so it appears as Windows PowerShell).
- Any error → `exit 1`. Ported from the old pipeline's script of the same name.

## Who calls it

```mermaid
flowchart LR
  run["jobhunt run"] --> rd["runner.run_daily"]
  rd --> tt["runner.toast_text(status)"]
  tt -->|"(title, body) or None"| nt["core/notify.toast(root, title, body)"]
  nt -->|"powershell.exe -NoProfile -ExecutionPolicy Bypass -File"| ps["scripts/notify.ps1"]
```

- `toast(root, title, body)` in [[core-notify]] runs `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/notify.ps1 -Title ... -Body ...` with a 30 s timeout. It trims the title to 120 and the body to 400 characters, returns `True` only on exit code 0, and never raises. On a non-Windows OS, or if the script is missing, it does nothing.
- [[runner]] calls it (in a thread, `asyncio.to_thread`) at the end of [[Daily run]] when `[runner] toast = true` (default; `jobhunt run --no-toast` turns it off) and `toast_text` returns something:
  - problems → "jobhunt: N problem(s)" with the first three, each cut to 120 characters;
  - otherwise decisions waiting → "jobhunt: N decision(s) wait for you" with counts per kind and a pointer to `jobhunt console`;
  - nothing to say → no toast.

## Privacy

The toast holds counts and short reasons, never answers or résumé content (docstring of `core/notify.py`). It is shown only on your own screen. See [[Privacy model]].

## Tests

- [[Test suite#test_runner.py]] monkeypatches `runner.notify.toast` to collect toasts and checks `toast_text`.

## Related

- [[script-jobhunt-daily-cmd]]
- [[Daily run]]
- [[runner]]
- [[core-notify]]
- [[config-settings]]
- [[Runbook - daily run]]
- [[ADR-039-daily-runner]]
