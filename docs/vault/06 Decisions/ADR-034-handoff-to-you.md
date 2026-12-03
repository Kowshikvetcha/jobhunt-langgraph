---
type: adr
tags: [jobhunt/adr, jobhunt/browser, jobhunt/application]
source: docs/decisions/ADR-034-handoff-to-you.md
milestone: M6c
aliases: [ADR-034, "ADR 034", Hand-off decision]
---

# ADR-034: Forms nothing here should fill are handed to you, and your "applied" is recorded

> **A `handoff` interrupt of its own: you apply by hand with the tailored résumé, then answer `applied` or `skipped`; "applied" becomes a `confirmed` attempt so the job is never started again.**

## Status
Accepted · **M6c** · 2026-11-30

## Context
- Some applications can't or shouldn't be automated: Workday-like sites (account, several steps), a password field, a bot check (never solved or worked around), an agent that gives up.
- Until M6c these went to the ordinary approval as "not supported" and ended "approved, nothing submitted" — nothing recorded that you then applied yourself, so the job could be started again.

## Decision
- **Option 3, a pause of its own.**
- `fill_form` reports `handoff` (with the reason) for channel `handoff`: set by `load_job` for an unsupported ATS, or by `read_form` for an account, a captcha, an off-site form, or an agent that couldn't read it.
- `route_after_prepare` sends it to the `handoff` interrupt (`HandoffAnswer`: `applied` | `skipped`, a note). The node only builds the payload and reads the answer; `record` does the rest.
- `applied` → outcome `applied_by_you`, stage `done`, and `AttemptStore.record_manual` (a `confirmed` attempt, safe to repeat). The partial unique index and `already_applied` then refuse the job and the same role at the same company under another id.
- `skipped` → `skipped_by_you`, stage `rejected`, nothing recorded as sent.
- CLI `jobhunt done <#> applied|skipped [--note]`. No answers are resolved for a hand-off; the tailored résumé is still built.

## Alternatives considered
| Option | Verdict |
|---|---|
| Skip them | you lose jobs you may want |
| The ordinary approval with a note | "approve" would mean nothing |
| **A hand-off pause + recorded outcome** (chosen) | every job ends in a known state |

## Consequences / trade-offs
- Every job ends in a known state, including those you send yourself.
- The daily runner can prepare hand-offs; they wait like approvals.
- `jobhunt attempts` lists hand-applied jobs next to submitted ones.

## Where in the code
- [[apply-nodes]] — `handoff`, `_record_handoff`, `route_after_prepare`
- [[core-attempts]] — `record_manual`
- [[apply-state]] — `HandoffAnswer`
- [[Test suite#test_portal_flow.py]]

## Concepts
- [[Hand-off]] · [[Interrupts]] · [[Attempt lifecycle]] · [[Partial unique index]]

## Related ADRs
- [[ADR-030-live-submit-protocol]] · [[ADR-032-portal-forms-read-from-the-page]] · [[ADR-033-form-agent-constrained-reader]]
- [[ADR-043-forms-in-your-chrome]] — never working around bot checks

## Related
- [[Decisions MOC]]
- [[Ch14-agents]]
- [[CLI reference#jobhunt done]]
- [[Runbook - review and approve]]
