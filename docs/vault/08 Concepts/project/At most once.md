---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/safety]
source: src/jobhunt/apply/submit.py, src/jobhunt/core/attempts.py
milestone: M6b
aliases: [at-most-once, submit protocol, never twice]
---
# At most once

> **In one sentence:** an application may be skipped but never sent twice: the click is recorded before it happens, a recorded click is never repeated, and anything uncertain goes to you instead of a retry.

## Why it matters here
LangGraph may run a node again (a crash before its checkpoint, `jobhunt continue`, a retry). For a dry run that is fine; for a submit it would be a second application ([[ADR-030-live-submit-protocol]]).

## How jobhunt uses it
- `submit` in [[apply-submit]] reads this application's last attempt **first**: a recorded click → ask you; `confirmed` → report it; a stale `started` → close as `not_sent`.
- Eight gates, all before anything is claimed ([[Approval packet hash]], [[Dry run vs live]], [[Permission in context]], `[submit] enabled`, clean read-back, résumé hash, open blockers, already applied, Gmail health).
- `claim` → [[Partial unique index]] refuses a second blocking attempt; `mark_clicked` → [[Write-ahead record]]; then the click.
- After the click every error is `submit_unconfirmed` and the thread pauses at `check_sent` ([[Attempt lifecycle]]).

## The shape
```python
prior = await asyncio.to_thread(attempts.latest_for_application, app_id)
if prior and prior["status"] in HUMAN_ONLY:
    return _out("unconfirmed", "a click was already recorded: never clicked twice")
...
await asyncio.to_thread(attempts.mark_clicked, aid)   # durable first
await button.click()                                    # then the side effect
```

## Gotchas
- The checkpoint cannot be the record of the side effect; the `attempts` row (`synchronous=FULL`) is.
- Before clicking, `submit` refills the form and compares read-backs (`compare_readback`): any change sends you back to approval.
- On Naukri, **Apply** itself may be the submit, so it is treated as a click ([[ADR-036-naukri-apply-after-approval]]).

## Learn more
[[Ch13-side-effects]] · [[ADR-030-live-submit-protocol]] · [[Test suite#test_submit_flow.py]]

## Related
[[Write-ahead record]] · [[Partial unique index]] · [[Attempt lifecycle]] · [[Safety model]] · [[Runbook - live submit]]
