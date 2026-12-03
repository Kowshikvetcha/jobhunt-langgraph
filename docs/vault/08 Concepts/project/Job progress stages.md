---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/mail]
source: src/jobhunt/core/mail_store.py, src/jobhunt/tracker/rules.py
milestone: M8
aliases: [job_progress, STAGES, advance, applied, confirmation, assessment, interview, offer, rejection]
---
# Job progress stages

> **In one sentence:** where a sent application stands, from its mail: `applied < confirmation < assessment < interview < offer`, with `rejection` ending it; a job's stage only ever moves forward.

## Why it matters here
The tracker reads replies so you don't have to; a stage that could move backwards (an old confirmation arriving after an interview invite) would mislead you.

## How jobhunt uses it
- `STAGES` and `RANK` in [[core-mail-store]]; `MailStore.advance(job_id, stage, stage_at, mail_id)` writes [[table-job_progress]] only if the new stage ranks higher; safe to repeat.
- `tracker.rules.STAGE` maps a mail category to a stage (`recruiter` / `other`: none) ([[tracker-rules]]); `match` in [[tracker-nodes]] decides which application a mail is about — code, not the model.
- `MailStore.progress()` lists every job you applied to (a confirmed attempt) or have mail about; `jobhunt progress` ([[CLI reference#jobhunt progress]]).
- The console colours stages (`STAGE_TONES`, `REPLY_STAGES` in [[web-view]]).

## The shape
```python
STAGES = ("applied", "confirmation", "assessment", "interview", "offer", "rejection")
RANK = {s: i for i, s in enumerate(STAGES)}
if row is not None and RANK[row["stage"]] >= RANK[stage]:
    return False   # never backwards
```

## Gotchas
- Mail the matcher cannot tie to one application stays unmatched for `jobhunt mail link`.
- Distinct from [[Application stages]], which track the thread, not the company's replies.

## Learn more
[[Ch15-classification-streaming]] · [[ADR-037-tracker-rules-batched-llm-code-match]] · [[Test suite#test_tracker.py]]

## Related
[[Batched classification]] · [[Application stages]] · [[Tracker (graph)]] · [[table-job_progress]] · [[Runbook - tracking replies]]
