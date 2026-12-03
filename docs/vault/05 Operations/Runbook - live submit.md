---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook, jobhunt/safety]
source: src/jobhunt/apply/submit.py, config/settings.toml, docs/decisions/ADR-030
milestone: M6b
aliases: [Going live, Submit]
---

# Runbook - live submit

> **Send one application for real: enable submits, start a live thread, review the read-back, approve with `--submit` and the company name, then confirm the result.**

## Before the first live send

1. `jobhunt doctor` — "live submit" and "gmail" green ([[Runbook - Gmail login]]). Gmail is required (`[submit] require_gmail`) to read security codes and receipts — not for Naukri.
2. Set `[submit] enabled = true` in your settings override. Consider `[browser] submit_headless = false` (default) so you can watch.
3. Do one dry run on the same ATS first.

## Steps

1. `jobhunt apply JOB --live` (or the console's Start with live).
2. Answer the pauses ([[Runbook - review and approve]]).
3. `jobhunt review APP --open` — read every field in the read-back; check blockers ≤ `max_open_blockers` (2).
4. `jobhunt approve APP --submit` — type the company name when asked. In the console: tick send **and** type the company.
5. The submit node claims a write-ahead attempt, clicks once, then waits for the confirmation page (45 s), a security code by mail (up to 8 min) or the receipt mail (2 min).
6. If it cannot confirm: you get a `check_sent` pause → `jobhunt sent APP confirmed|not_sent`.
7. `jobhunt attempts` shows the attempt state.

## Safety notes

- **At most once:** a partial unique index allows one open attempt per job; `mark_clicked` is written before the click, so a crash after the click is treated as "maybe sent", never retried ([[At most once]], [[Write-ahead record]]).
- Permission exists only in the runtime context of your approve call; the daily run never has it ([[Permission in context]]).
- Naukri: you approve *before* Apply, because the drawer submits as it goes ([[ADR-036-naukri-apply-after-approval]]).
- Never answer `not_sent` unless you are sure — that re-opens the job.

## Related

- [[Safety model]]
- [[apply-submit]]
- [[Attempt lifecycle]]
- [[Dry run vs live]]
- [[ADR-030-live-submit-protocol]]
- [[CLI reference#jobhunt approve]]
- [[Operations MOC]]
