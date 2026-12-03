---
type: adr
tags: [jobhunt/adr, jobhunt/naukri, jobhunt/safety]
source: docs/decisions/ADR-036-naukri-apply-after-approval.md
milestone: M7
aliases: [ADR-036, "ADR 036", Naukri apply decision]
---

# ADR-036: Naukri — your approval before the Apply click; a drawer answered only from what you approved or confirmed

> **Apply is clicked only after approval and recorded before the click; each drawer question is answered from your approved answer, rules over facts, or saved answers — never an LLM; anything else closes the drawer before its Save and comes back to you through `answers_again`.**

## Status
Accepted · **M7** · 2026-11-30

## Context
- On Naukri questions aren't known before Apply: Apply either applies at once or opens a chat drawer asking questions one by one; the last Save applies.
- The old pipeline clicked Apply without approval, answered from a JSON file, skipped unknowns, and could read the question it had just answered (a stale-read race).
- **Abandonment check (read-only):** of drawers the old system closed before their last Save, every posting still open offers "Apply" again; jobs actually applied show "Applied". So closing a drawer sends nothing, and the job page says so.

## Decision
- `read_form` (channel `naukri`) reads the job page (`job_page`): **Apply** → a reading with questions met in earlier tries; **Apply on company site** → hand-off without clicking; **Applied** → hand-off (to record it); **expired** → thread ends `posting_closed`; login page or bot check stops the run.
- `fill_form` marks the form `ready`; dry-run threads never click Apply.
- `submit` (live, `--submit`, all M6b gates except Gmail): re-read the page (must offer Apply), **record the click, click Apply**, then `run_drawer`. `_drawer_answerer`: your approved answer to that question, else `rules_then_bank`; never an LLM. Optional unanswered questions skipped. After a Save, the next question is the first *new* recruiter message.
- Anything else → drawer **closed before its Save**, page re-read; only if it offers Apply again is the attempt `withdrawn` (`submit_clicked → not_sent`, with evidence) — the one automatic "not sent" after a click. The unanswered question routes to **`answers_again`** (the same answers subgraph as a second node), then `fill_form → prepare → approve`.
- Applied text or badge → `confirmed`; anything unclear → `submit_unconfirmed`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Click Apply to read the questions, then ask | the click may itself apply |
| Approve first, LLM answers in the drawer | you never saw those answers |
| **Approve first; only approved/rule/bank answers; else close and ask** (chosen) | nothing unapproved reaches the site |

## Consequences / trade-offs
- Every drawer answer and its source are in the outcome.
- A new question costs one more approval; its answer is saved for next time.
- "Apply on company site" jobs are yours to apply to.
- Naukri sends your profile résumé unless the drawer asks for a file (then the approved PDF).
- Drawer behaviour is tested against a fixture built from Naukri's markup.

## Where in the code
- [[apply-channels-naukri]] — `wait_next`, `write`, `run_drawer`, `reread`
- [[apply-submit]] — `_apply_on_naukri`, `_drawer_answerer`, `route_after_submit`
- [[apply-nodes]] — `_read_naukri`
- [[apply-graph]] — `answers_again`
- [[core-attempts]] — `withdrawn`
- [[Test suite#test_naukri_flow.py]]

## Concepts
- [[At most once]] · [[Write-ahead record]] · [[Hand-off]]
- [[Answer bank]] · [[Facts file]] · [[Joins]] — why a second node, not a loop into `answers`

## Related ADRs
- [[ADR-030-live-submit-protocol]] · [[ADR-034-handoff-to-you]] · [[ADR-035-naukri-scan-in-the-browser]]
- [[ADR-023-answers-subgraph]]

## Related
- [[Decisions MOC]]
- [[Ch08-interrupts]]
- [[Ch13-side-effects]]
- [[Application (graph)]]
