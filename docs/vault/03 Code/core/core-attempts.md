---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/storage, jobhunt/safety]
source: src/jobhunt/core/attempts.py
milestone: M6b
aliases: [core/attempts.py, jobhunt.core.attempts, AttemptStore, AttemptBlocked]
---

# core/attempts.py

> **`AttemptStore`: the fail-closed record of every live submit, written before the click, so a job is never applied to twice.**

## Purpose

Holds the live-submit protocol from [[ADR-030-live-submit-protocol]]. Every real submit gets one row in [[table-attempts]], and the row moves through a small set of states. The click is recorded **before** it happens. Once a click is recorded, only the site's confirmation or your own answer can close the row. The store also keeps the used security codes ([[table-otp_codes]]), so one emailed code is never typed twice.

## Where it sits

- **Built by:** [[core-services]], on its own connection with the default `synchronous=FULL`, so a recorded click survives a crash.
- **Used by:** [[apply-submit]] (claim, click, finish, withdraw, OTP), [[apply-nodes]] (hand-off: `record_manual`), [[cli]] (`attempts`, `resolve`), [[core-applications]] (`job_status` reads confirmed attempts).
- **Calls:** SQLite and `utc_now` from [[core-jobs]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `BLOCKING` | const | `started`, `submit_clicked`, `submit_unconfirmed`, `confirmed`: states that block another attempt |
| `HUMAN_ONLY` | const | `submit_clicked`, `submit_unconfirmed`: only you can resolve these |
| `LEGAL_SUFFIXES` | const | inc, llc, ltd, gmbh, labs and similar, dropped when comparing companies |
| `AttemptBlocked(existing)` | exception | carries the attempt in the way |
| `normalize_company` / `normalize_title` | functions | lowercase words; drop legal suffixes and requisition codes in brackets |
| `.expire_stale(job_id, minutes)` | method | a `started` row older than the limit never clicked, so it becomes `not_sent` |
| `.claim(app_id, job_id, packet_hash, resume_sha)` | method | inserts `started`; the partial unique index refuses a second blocking row and raises `AttemptBlocked` |
| `.record_manual(...)` | method | you applied by hand: a `confirmed` row; safe to repeat |
| `.mark_clicked(id)` | method | `started` → `submit_clicked`, written before the click |
| `.finish(id, status, **fields)` | method | `not_sent` only from `started`; `confirmed` / `submit_unconfirmed` only after a click |
| `.withdrawn(id, evidence)` | method | Naukri only: `submit_clicked` → `not_sent`, and only with the page's evidence |
| `.resolve(id, status, note)` | method | your answer to "did it go through?" for human-only rows |
| `.get` / `.latest_for_application` / `.blocking_for_job` / `.open_blockers` / `.listing` | methods | reads |
| `.already_applied(job_id, company, title)` | method | a confirmed attempt for the same company + title under **another** job id |
| `.otp_used()` / `.record_otp(code, id)` | methods | the [[Security codes]] ledger |

## How it works

```mermaid
stateDiagram-v2
    [*] --> started: claim
    started --> not_sent: finish (refused before click) / expire_stale
    started --> submit_clicked: mark_clicked (before the click)
    submit_clicked --> confirmed: finish (thank-you page)
    submit_clicked --> submit_unconfirmed: finish (no confirmation)
    submit_clicked --> not_sent: withdrawn (Naukri, with evidence)
    submit_unconfirmed --> confirmed: resolve (you)
    submit_unconfirmed --> not_sent: resolve (you)
```

Every transition is a guarded `UPDATE ... WHERE status = ...`. If the row is not in the expected state, `rowcount` is 0 and the method raises. A buggy caller therefore cannot move an attempt backwards.

## Design decisions

- [[ADR-030-live-submit-protocol]] — the states, write-ahead click, human resolution.
- [[ADR-036-naukri-apply-after-approval]] — `withdrawn` and the evidence it needs.
- [[ADR-031-gmail-security-codes]] — codes are used once.
- [[ADR-034-handoff-to-you]] — a hand-applied job is `confirmed`.

## Concepts used

[[Attempt lifecycle]] · [[Write-ahead record]] · [[At most once]] · [[Fail closed]] · [[Partial unique index]] · [[Security codes]] · [[Hand-off]]

## Libraries

[[lib-sqlite]] · [[lib-python-stdlib]] (`re`, `threading`, `datetime`)

## Config and data

[[table-attempts]] · [[table-otp_codes]] · reads [[table-jobs]]; `[submit] stale_started_minutes` in [[config-settings]].

## Tests

[[Test suite#test_attempts.py]] (every transition and guard, normalisation, OTP ledger) · [[Test suite#test_submit_flow.py]] · [[Test suite#test_naukri_flow.py]] (withdrawn).

## Gotchas

- A clicked attempt is **never** "failed". After the click every error means "unconfirmed", because the form may have reached the company.
- `not_sent` is the only end state that does not block the job. A refused try may be retried; a confirmed job is never applied to again.
- `already_applied` catches the same posting listed under two job ids. A duplicate under the same id is already stopped by the unique index.
- `claim` releases the lock before it looks up the blocker, so the reported blocker is read in a second query.

## Related

- [[apply-submit]]
- [[core-applications]]
- [[table-attempts]]
- [[Attempt lifecycle]]
- [[Safety model]]
- [[Runbook - live submit]]
- [[pkg-core]]
