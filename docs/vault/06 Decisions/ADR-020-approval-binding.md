---
type: adr
tags: [jobhunt/adr, jobhunt/application, jobhunt/safety]
source: docs/decisions/ADR-020-approval-binding.md
milestone: M3
aliases: [ADR-020, "ADR 020", Approval binding decision]
---

# ADR-020: Approvals are bound to a packet hash; mode is fixed in state; validated answers

> **`prepare` stores a `packet_hash`; your approval carries the hash you were shown; `submit` refuses on mismatch. `mode` is written into state at start; human answers are validated by `response_schema`.**

## Status
Accepted · **M3** (enforced for real in M6b) · 2026-11-29

## Context
- "Approve" must mean "submit exactly what I looked at", even if the form is prepared again later (a new screening question appears).
- Whether a thread may submit at all must not depend on which command resumed it.

## Decision
- **Packet hash:** `prepare` stores `packet_hash` (sha256 of the packet, 16 hex chars). The CLI shows it; the resume value carries it; `approve` re-interrupts with an error if it doesn't match; `submit` refuses (`refused`) if `approval.packet_hash != packet_hash`.
- **Mode in state:** `mode` (`dry_run` / `live`) is written when the thread starts. `submit` acts only if the thread's mode **and** the current run's context mode are both `live`. M3 created dry-run threads only.
- **Validated answers:** `interrupt(..., response_schema=Decision)` — an invalid answer raises `ValidationError`, nothing is saved, the thread keeps waiting.

## Alternatives considered
| Option | Verdict |
|---|---|
| Approval as a boolean in state | an approval for one packet would cover any later version |
| **Approval carries the packet hash** (chosen) | tied to content; submit recomputes and compares |
| Re-approve on every resume | tiresome, and still not tied to content |

## Consequences / trade-offs
- An old approval can never submit a changed form (M6b re-prepares before submitting).
- A live thread can't be pushed to submit by a dry-run tool, nor a dry-run thread by a live one.
- Interrupt nodes only build payloads and read answers: they re-run on every resume.

## Where in the code
- [[apply-nodes]] — `prepare`, `approve`
- [[apply-submit]] — the hash and mode gates
- [[apply-state]] — `Decision`, `ApplicationState`
- [[apply-driver]] — `decide` resumes with the hash
- [[Test suite#test_application.py]] — `test_approval_for_another_packet_asks_again`, `test_submit_is_live_only_if_thread_and_run_both_say_so`

## Concepts
- [[Approval packet hash]] · [[Dry run vs live]] · [[Permission in context]]
- [[Interrupts]] · [[Command resume]]

## Related ADRs
- [[ADR-025-pdf-and-artifacts]] — the résumé file's hash in the packet
- [[ADR-029-greenhouse-dry-run-fill]] — the form as read back in the packet
- [[ADR-030-live-submit-protocol]] — the gates that enforce it
- [[ADR-023-answers-subgraph]] — answers summary in the hash

## Related
- [[Decisions MOC]]
- [[Ch08-interrupts]]
- [[Safety model]]
- [[CLI reference#jobhunt approve]]
- [[Runbook - review and approve]]
