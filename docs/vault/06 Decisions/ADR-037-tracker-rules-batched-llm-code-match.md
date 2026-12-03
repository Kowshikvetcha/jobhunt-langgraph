---
type: adr
tags: [jobhunt/adr, jobhunt/tracker, jobhunt/llm]
source: docs/decisions/ADR-037-tracker-rules-batched-llm-code-match.md
milestone: M8
aliases: [ADR-037, "ADR 037", Tracker decision]
---

# ADR-037: The tracker — rules screen the mail, an LLM sorts it in checked batches, code matches it

> **Graph `tracker`: `fetch_mail → screen → classify × N → match → finish`; rules on sender/subject/snippet decide what is read; batches of 6 emails per structured call, each answer checked (ids, a verbatim quote, re-asked alone once); code ties mail to an application; progress moves forward only.**

## Status
Accepted · **M8** · 2026-11-30

## Context
- After sending, outcomes arrive by email: confirmation, assessment, interview, offer, rejection.
- A real inbox is mostly unrelated mail; application mail comes from dozens of ATS templates and recruiters' own wording; "which application is this about?" changes your record. The old pipeline only noticed replies to mail it had sent.

## Decision
- **Screen by rules** on sender, subject and Gmail's snippet: ignored subjects (codes, alerts), ATS/job-site senders, mail naming a company you applied to, job words. Everything else ignored unread.
- **Classify in batches** (`batch_size` 6), one `Send` per batch, `max_concurrency` parallel calls; structured output `MailBatch` (id, category, company, role, verbatim quote). Categories: confirmation, rejection, interview, assessment, offer, recruiter, other.
- **Check every answer:** each id exactly once; a quote found in *that* email; company and role blanked unless the email contains them. A failed answer is asked again alone, once; still wrong → `unclassified`.
- **Match in code:** a company the mail names is the only key (else sender name, then a non-ATS, non-mailbox domain); applications started before the mail, sent ones first; one company → it; several → clearly best title; else unmatched for `jobhunt mail link`.
- **Progress** per job in `job_progress`, forward only (applied < confirmation < assessment < interview < offer); a rejection ends it.
- `llm = false` or the budget: job mail waits `pending`; a failed batch (`classify_failed`) leaves its mail pending. One bad batch never fails the run.
- Runs continue from the newest mail last read (minus one minute; known ids skipped), oldest first.

## Alternatives considered
| Option | Verdict |
|---|---|
| Rules only | ATS wording varies too much ("move forward with other candidates" vs "with you") |
| LLM reads every email and picks the application | expensive, sends private mail away, lets a model change your record |
| **Rules screen, LLM sorts checked batches, code matches** (chosen) | cheap, private, auditable |

## Consequences / trade-offs
- A small fraction of the inbox reaches the model, a few emails per call; re-runs cost nothing for sorted mail.
- A wrong *category* is possible; a wrong *match* is designed not to be (ambiguity goes to you).
- `jobhunt progress` shows where each sent application stands; the token needs only `gmail.readonly`.

## Where in the code
- [[tracker-graph]] · [[tracker-nodes]] — `fetch_mail`, `screen`, `route_classify`, `classify`, `match`, `finish`, `sort_texts`
- [[tracker-rules]] — `screen`, `company_keys`, `same_company`, `match`, `STAGE`
- [[tracker-prompts]] — `MailBatch`, `check`, `excerpt`
- [[core-mail-store]] — `advance`
- [[table-mail]] · [[table-mail_runs]] · [[table-job_progress]]
- [[Test suite#test_tracker.py]]

## Concepts
- [[Batched classification]] · [[Rules-first funnel]] · [[Job progress stages]]
- [[Send fan-out]] · [[max_concurrency]] · [[Stream modes]] · [[Citations]]

## Related ADRs
- [[ADR-014-rules-first-llm-facts]] · [[ADR-038-mail-privacy]] · [[ADR-042-gmail-login]]

## Related
- [[Decisions MOC]]
- [[Ch15-classification-streaming]]
- [[Tracker (graph)]]
- [[Runbook - tracking replies]]
