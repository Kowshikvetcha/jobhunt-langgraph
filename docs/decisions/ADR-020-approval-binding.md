# ADR-020: Approvals are bound to a packet hash; mode is fixed in state; validated answers

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M3 (enforced for real in M6b)

## Context
"Approve" must mean "submit exactly what I looked at", even if the form is
prepared again later (a new screening question appears on page 3). And whether
a thread may submit at all must not depend on which command resumed it.

## Options considered
1. **Approval as a boolean** in state. An approval given for one version of the packet would cover any later version.
2. **Approval carries the hash of the packet shown**; submit recomputes and compares.
3. **Re-approve on every resume.** Safe but tiresome, and still not tied to content.

## Decision
Option 2, plus two related rules.
- `prepare` stores `packet_hash` (sha256 of the packet, 16 hex chars). The CLI shows it; the resume value carries it; `approve` re-interrupts with an error if it does not match; `submit` refuses (`refused`) if `approval.packet_hash != packet_hash`.
- `mode` (`dry_run` / `live`) is written into the thread's state when it starts. `submit` acts only if the thread's mode AND the current run's context mode are both `live`. M3 creates dry-run threads only and has no real submit.
- Human answers are validated by `interrupt(..., response_schema=Decision)`: an invalid answer raises `ValidationError`, nothing is saved, the thread keeps waiting.

## Consequences
- An old approval can never submit a changed form (M6b re-prepares before submitting).
- A live thread cannot be advanced to submit by a dry-run tool, nor a dry-run thread by a live one.
- Interrupt nodes only build payloads and read answers: they re-run on every resume.

## Links
- https://docs.langchain.com/oss/python/langgraph/interrupts
- `src/jobhunt/apply/nodes.py` (`approve`, `submit`), `src/jobhunt/apply/state.py` (`Decision`)
- `tests/test_application.py` (`test_approval_for_another_packet_asks_again`, `test_submit_is_live_only_if_thread_and_run_both_say_so`)
