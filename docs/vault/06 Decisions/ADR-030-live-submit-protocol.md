---
type: adr
tags: [jobhunt/adr, jobhunt/browser, jobhunt/safety]
source: docs/decisions/ADR-030-live-submit-protocol.md
milestone: M6b
aliases: [ADR-030, "ADR 030", Live submit protocol]
---

# ADR-030: Live submit — at most once, written ahead, enforced by SQLite, unknowns resolved by you

> **A write-ahead `attempts` table on a `synchronous=FULL` connection, a partial unique index, every gate before the claim, a refill that must match the approved read-back, the click recorded before it happens, and a human for every unknown.**

## Status
Accepted · **M6b** · 2026-11-30

## Context
- Submitting is irreversible and needs your approval every time.
- A node may run again after a crash or `continue`; a page can't survive a checkpoint; a site may never confirm, or email a code minutes later.
- The old protocol (claim first, record the click before it, never "failed" after a click, a blocker cap, a Gmail health gate) worked.

## Decision
- **Attempts table** (migration 5), statuses `started → submit_clicked → confirmed | submit_unconfirmed`, `started → not_sent`; you resolve `submit_unconfirmed → confirmed | not_sent`. Transitions guarded in SQL.
- **Partial unique index** on `job_id` for blocking statuses (`started`, `submit_clicked`, `submit_unconfirmed`, `confirmed`); `already_applied` matches company + title across job ids.
- **First lines of `submit`:** a recorded click is never repeated (→ `check_sent`); `confirmed` is reported; this thread's own `started` attempt is closed as `not_sent`.
- **Gates before the claim:** packet hash; `state.mode == "live"` *and* `context.allow_submit` (only from `approve --submit` / `continue --submit`); `[submit] enabled` (off by default); approved form `filled`; résumé hash unchanged; open blockers ≤ `max_open_blockers` (2); not already applied; Gmail healthy when `require_gmail`.
- **One node does the rest:** refill and read back (any difference → `not_sent`, back to `fill_form → prepare → approve`); button ready; `mark_clicked`; click; confirmation or emailed code; `finish`. Any error after the click → `submit_unconfirmed`, never raised.
- `check_sent` interrupt for unconfirmed submits; `jobhunt sent` resolves. Nothing retries a clicked submit.
- Live submits run in a visible window by default (`submit_headless = false`). `GRAPH_VERSION = "application-v5"`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Rely on checkpoints | wrong after a crash between click and checkpoint |
| Click, then record | a crash between them loses a sent application |
| **Write-ahead attempts + index + gates + re-verify + human** (chosen) | at most once, across processes and crashes |

## Consequences / trade-offs
- At most one application per job; the worst case is a question to you.
- A live attempt needs three acts: `apply --live`, the switch in preferences, `approve --submit` with the company name typed.
- The daily runner can prepare live attempts but never submit them.
- Unresolved attempts beyond the cap stop all submitting.

## Where in the code
- [[apply-submit]] — `submit`, `_fill_and_click`, `compare_readback`, `check_sent`, `route_after_submit`
- [[core-attempts]] — `claim`, `mark_clicked`, `finish`, `resolve`, `already_applied`, `expire_stale`
- [[core-db]] — migration 5 · [[table-attempts]] · [[table-otp_codes]]
- [[apply-driver]] — `decide(..., allow_submit)`, `answer_sent`
- [[Test suite#test_attempts.py]] · [[Test suite#test_submit_flow.py]]

## Concepts
- [[At most once]] · [[Write-ahead record]] · [[Partial unique index]]
- [[Attempt lifecycle]] · [[Permission in context]] · [[Read-back]]

## Related ADRs
- [[ADR-019-applications-table-leases]] · [[ADR-020-approval-binding]] · [[ADR-029-greenhouse-dry-run-fill]]
- [[ADR-031-gmail-security-codes]] · [[ADR-036-naukri-apply-after-approval]]

## Related
- [[Decisions MOC]]
- [[Ch13-side-effects]]
- [[Safety model]]
- [[Runbook - live submit]]
- [[CLI reference#jobhunt sent]]
