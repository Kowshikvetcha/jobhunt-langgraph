---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/hitl]
source: src/jobhunt/apply/nodes.py, src/jobhunt/apply/channels/portal.py, src/jobhunt/core/attempts.py
milestone: M6c
aliases: [handoff, apply by hand, jobhunt done, HandoffAnswer]
---
# Hand-off

> **In one sentence:** a pause for a form nothing in jobhunt should fill: you apply yourself with the tailored résumé and answer `jobhunt done <#> applied|skipped`.

## Why it matters here
Some forms want an account, show a bot check, or live on a system with no filler. jobhunt never works around a bot check; it hands the job to you and still records the outcome ([[ADR-034-handoff-to-you]]).

## How jobhunt uses it
- Reasons a reading becomes `status: "handoff"`: an unsupported ATS, a host in `HANDOFF_HOSTS` (Workday, iCIMS, Taleo, …) or `needs_handoff()`, a password field, a captcha (`bot_check`), the [[Form agent]] unable to read it, its call limit, or a spent budget ([[apply-channels-portal]], [[apply-nodes]]).
- `route_after_prepare` sends it to `handoff`, an [[Interrupts|interrupt]] node with `response_schema=HandoffAnswer` (`applied` / `skipped`).
- `record` → `_record_handoff` → `AttemptStore.record_manual`: "applied" becomes a `confirmed` attempt, so the job (and the same role at the same company under another id) is never applied to again ([[Attempt lifecycle]]).
- Answered by `driver.answer_handoff`, from the CLI or the console ([[CLI reference#jobhunt done]]).

## The shape
```python
answer: HandoffAnswer = interrupt(payload, response_schema=HandoffAnswer)
return {"handoff": answer.model_dump(), "events": [f"{utc_now()} handoff: {answer.done}"]}
```

## Gotchas
- Same rule as every pause: recording "you applied" is a side effect, so it happens in `record`, after the pause.
- Jobs with no ATS at all used to go to approval; they now go to the hand-off.

## Learn more
[[Ch14-agents]] · [[ADR-034-handoff-to-you]] · [[Test suite#test_portal_flow.py]]

## Related
[[Interrupts]] · [[Form agent]] · [[Attempt lifecycle]] · [[Workflow vs agent]] · [[Runbook - review and approve]]
