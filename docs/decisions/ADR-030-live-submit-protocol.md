# ADR-030: Live submit: at most once, written ahead, enforced by SQLite, unknowns resolved by you

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M6b

## Context
Submitting an application is irreversible, and the plan requires your
approval for every submit. A LangGraph node may run again after a crash or a
`continue`; a Playwright page cannot survive a checkpoint; a site may never
confirm, or may ask for an emailed code minutes later. The old pipeline's
protocol (jh/store.py, jh/safety.py) worked: claim first, record the click
before it, never "failed" after a click, a blocker cap, a Gmail health gate.

## Options considered
1. **Rely on checkpoints**: the submit node runs once because LangGraph saved that it ran. Wrong after a crash between the click and the checkpoint.
2. **Click, then record.** A crash between the two loses a sent application.
3. **Write-ahead attempts in the domain DB**, read on the node's first lines, a partial unique index, gates before the claim, re-verification before the click, a human for every unknown.

## Decision
Option 3, in `apply/submit.py` and `core/attempts.py`.
- **Attempts table** (migration 5) on its own `synchronous=FULL` connection; statuses `started → submit_clicked → confirmed | submit_unconfirmed`, `started → not_sent`, and you resolve `submit_unconfirmed → confirmed | not_sent`. Transitions are guarded in SQL (`finish(not_sent)` only from `started`).
- **Partial unique index** on `job_id` for blocking statuses (`started`, `submit_clicked`, `submit_unconfirmed`, `confirmed`); `already_applied` matches company + title across job ids.
- **First lines of `submit`**: a recorded click is never repeated (→ `check_sent`); `confirmed` is reported; this thread's own `started` attempt is closed as `not_sent` (its run died before a click).
- **Gates before the claim**: approval = packet hash; `state.mode == "live"` and `context.allow_submit` (set only by `approve --submit` / `continue --submit`); `[submit] enabled` (off by default); approved form `filled`; résumé file hash unchanged; open blockers ≤ `max_open_blockers` (2); not already applied; Gmail healthy when `require_gmail`.
- **One node does the rest**: refill and read back; any difference from the approved read-back → `not_sent`, back to `fill_form` → `prepare` → approve; submit button ready (else `not_sent`); `mark_clicked`; click; confirmation or emailed code (ADR-031); `finish`. Every error after the click → `submit_unconfirmed`, never raised.
- **`check_sent` interrupt** for unconfirmed submits; `jobhunt sent` resolves the attempt. Nothing retries a clicked submit.
- Live submits run in a **visible** launched Chrome by default (`[browser] submit_headless = false`).
- `GRAPH_VERSION = "application-v5"`.

## Consequences
- At most one application per job, across processes and crashes; the worst case is a question to you.
- A live attempt needs three explicit acts: `apply --live`, the switch in your preferences, `approve --submit` with the company name typed.
- The daily runner (M9) can prepare live attempts but never submit them.
- Unresolved attempts beyond the cap stop all submitting until you answer them.

## Links
- https://docs.langchain.com/oss/python/langgraph/durable-execution
- `src/jobhunt/apply/submit.py`, `src/jobhunt/core/attempts.py`, `src/jobhunt/core/db.py` (migration 5)
- `tests/test_attempts.py`, `tests/test_submit_flow.py`, `docs/learn/13-side-effects.md`
- ADR-019 (leases), ADR-020 (approval binding), ADR-029 (dry-run fill)
