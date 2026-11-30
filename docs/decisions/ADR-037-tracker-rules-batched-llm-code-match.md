# ADR-037: The tracker: rules screen the mail, an LLM sorts it in checked batches, code matches it

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M8

## Context
After an application is sent, its outcome arrives by email: a confirmation,
an assessment, an interview invite, an offer, a rejection. The plan's tracker
graph reads Gmail since the last run, has the `fast` model classify each
email, matches it to a job deterministically, updates outcomes, and lists the
unmatched. The old pipeline had no classification: it only noticed replies to
emails it had sent itself.

A real inbox is mostly unrelated mail; an application's mail comes from
dozens of ATS templates and recruiters' own wording; and "which of my
applications is this about?" changes your record.

## Options considered
1. **Rules only** (subject and phrase patterns). Free, but ATS wording varies
   too much: "we have decided to move forward with other candidates" vs "we
   would like to move forward with you".
2. **An LLM reads every email and also picks the application.** Expensive,
   sends private mail away, and lets a model change your record.
3. **Rules screen, an LLM sorts what is left in checked batches, code matches.**

## Decision
Option 3, as graph `tracker` (`fetch_mail -> screen -> classify x N -> match -> finish`,
one-shot runs, no checkpointer):
- **Screen by rules** on sender, subject and Gmail's snippet only:
  ignored subjects (codes, alerts), ATS / job-site senders, mail naming a
  company you applied to, job words. Everything else is ignored unread.
- **Classify in batches** (`batch_size`, default 6) with one `Send` per
  batch and `max_concurrency` parallel calls; structured output `MailBatch`
  (id, category, company, role, a verbatim quote). Categories: confirmation,
  rejection, interview, assessment, offer, recruiter, other.
- **Check every answer**: each id exactly once, a quote found in that very
  email, company and role blanked unless the email contains them. A failed
  answer is asked again alone, once; still wrong -> `unclassified`.
- **Match in code**: a company the mail names is the only key (else the
  sender's name, then a non-ATS, non-mailbox domain); applications started
  before the mail, sent ones first; one company -> it; several -> the clearly
  best title; else unmatched, for `jobhunt mail link`.
- **Progress** per job in `job_progress`, forward only (applied <
  confirmation < assessment < interview < offer), a rejection ends it.
- `llm = false` or the daily budget: job-related mail waits as `pending` and
  is sorted by a later run; a failed batch (`classify_failed`) leaves its mail
  pending too. The run never fails on one bad batch.
- Runs continue from the newest mail the last one read (minus one minute;
  known ids are skipped); the oldest mail first, so a capped run is continued.

## Consequences
- A typical run sends a small fraction of the inbox to the model, a few
  emails per call; a re-run costs nothing for mail already sorted.
- A wrong category is possible; a wrong *match* is designed not to be (ambiguity goes to you).
- `jobhunt progress` shows where every sent application stands; M9's console and daily run build on it.
- No email is sent or changed: the token needs only `gmail.readonly`.

## Links
- https://docs.langchain.com/oss/python/langgraph/streaming
- `src/jobhunt/tracker/`, `src/jobhunt/core/mail_store.py`, `src/jobhunt/core/gmail.py`
- `tests/test_tracker.py`, `docs/learn/15-classification-streaming.md`
- ADR-014 (rules first, LLM facts), ADR-038 (mail privacy)
