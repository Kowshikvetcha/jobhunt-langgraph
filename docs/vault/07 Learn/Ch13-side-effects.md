---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/safety]
source: docs/learn/13-side-effects.md
milestone: M6b
aliases: ["Chapter 13", "13 — Side effects"]
---

# Ch13 — Side effects: sending an application at most once

> **A node can run twice, so the checkpoint can't be the record of a submit. A write-ahead `attempts` row, read first; the click recorded before it happens; a partial unique index; gates before the claim; a refill that must match; and every unknown handed to you.**

## The problem
Submitting can't be repeated. It must hold when the process dies at any line, the site never confirms or emails a code, a run resumes days later, or the form changed since approval. Goal: **at most once**, never "retry and hope".

```mermaid
stateDiagram-v2
    [*] --> started: claim (gates passed)
    started --> not_sent: refused before the click
    started --> submit_clicked: recorded BEFORE the click
    submit_clicked --> confirmed: thank-you seen
    submit_clicked --> submit_unconfirmed: no confirmation / error
    submit_unconfirmed --> confirmed: you
    submit_unconfirmed --> not_sent: you
```

## Concepts taught
- A node can run more than once — death between work and checkpoint re-runs it.
- [[Write-ahead record]] — `attempts` on `synchronous=FULL`; `submit`'s first lines read the last attempt (clicked → ask you; confirmed → report; `started` → close as `not_sent`).
- [[At most once]] — `mark_clicked` then `click`; every crash point lands somewhere safe.
- [[Partial unique index]] — one blocking attempt per job; `not_sent` outside so it can be retried; `already_applied` by company + title.
- Gates before the claim — packet hash, live mode + permission, `[submit] enabled`, clean read-back, résumé hash, blocker cap, not applied, Gmail readable.
- [[Permission in context]] — "this attempt is live" in state; "you want it sent now" (`allow_submit`) in context, so a later run never inherits it.
- [[Read-back]] again before acting — refill and `compare_readback`; any difference → `not_sent` → back to approval.
- [[Attempt lifecycle]] — `check_sent` interrupt: "did it go through?".
- [[Security codes]] — only mail since the click, code within 80 chars of "security code", company named, unused; Gmail errors propagate.
- (M7) A first click that may be the side effect — Naukri's Apply is recorded first; `withdrawn()` is the one automatic "not sent" after a click, only with the page's evidence (Apply offered again).

## In this repo
- [[apply-submit]] — `submit`, `_fill_and_click`, `check_sent`, `route_after_submit`, `_apply_on_naukri`, `_drawer_answerer`
- [[core-attempts]] — `claim`, `mark_clicked`, `finish`, `resolve`, `expire_stale`, `already_applied`, `withdrawn`
- [[core-db]] — migration 5 · [[table-attempts]] · [[table-otp_codes]]
- [[core-gmail]] — `health`, `security_code`, `otp_from_message`
- [[apply-channels-greenhouse]] — `submit_button`, `confirmation`, `wait_outcome`, `enter_code`
- [[apply-driver]] — `decide(..., allow_submit)`, `continue_`, `answer_sent`
- [[Test suite#test_attempts.py]] · [[Test suite#test_submit_flow.py]] · [[Test suite#test_naukri_flow.py]]

## Gotchas we hit
- **The first end-to-end test never saw "thank you"** — the fixture's select stand-in left a hidden required input; the protocol correctly ended `submit_unconfirmed`. A wrong assumption shows up as a question, not a duplicate.
- **"No confirmation seen" on every live submit, though all went through** — buttons still spinning; now 60 s after a code, 45 s otherwise, then the ATS receipt mail confirms (not when the code never arrived).
- **The first live code was turned away** — one ATS named the company only in the subject; now checked against subject + body, "verification code" counts too, and a test fakes only the Gmail API under the real reader.
- **A test that could reach real services** — `submit` now refuses before touching services.
- **Stale outcomes in a loop** — `approve` resets `outcome` on every decision.
- **Two connections, one write lock** — commit per statement.
- **Rich markup ate `[gmail]`** — escape square brackets.

## Try it
- [[CLI reference#jobhunt doctor]] · [[CLI reference#jobhunt apply]] (`--live`) · [[CLI reference#jobhunt review]] (`--open`)
- [[CLI reference#jobhunt approve]] (`--submit`, type the company) · [[CLI reference#jobhunt attempts]] · [[CLI reference#jobhunt sent]]
- Before a real submit see [[Runbook - live submit]].
- Experiments: swap mark/click and crash between; drop `confirmed` from the index; put `allow_submit` in state.

## ADRs
- [[ADR-030-live-submit-protocol]] · [[ADR-031-gmail-security-codes]] · [[ADR-036-naukri-apply-after-approval]]

## Next chapter
→ [[Ch14-agents]]

## Related
- [[Learn MOC]]
- [[Safety model]]
- [[Application (graph)]]
- [[Durability]]
