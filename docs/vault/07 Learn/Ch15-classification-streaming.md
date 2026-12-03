---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/tracker]
source: docs/learn/15-classification-streaming.md
milestone: M8
aliases: ["Chapter 15", "15 — Classification and streaming"]
---

# Ch15 — Classifying many items with an LLM, and streaming a run

> **The tracker screens mail by rules, sorts what's left in batches with checked answers, lets code (not the model) tie mail to an application, and streams each batch's result as it finishes.**

## The problem
Replies arrive by email. Most mail isn't about an application (cost and privacy); the model may sort but must not decide which of your applications changes; and a run with parallel calls should be watchable.

## Concepts taught
- [[Rules-first funnel]] — `screen()` uses sender, subject and Gmail's snippet only: ignored subjects → ATS/job-site senders → a company you applied to → job words → else ignored, body never downloaded.
- [[Batched classification]] — three ways: one call per item (`Send`), `model.abatch` in one node, several items per call. Here: batches of 6, one `Send` per **batch**, structured `MailBatch`. Provider batch APIs suit offline bulk, not a watched run.
- Checking a batch answer — every id exactly once; a quote copied from *that* email (catches cross-talk); company/role blanked unless present; failures re-asked **alone** once, else `unclassified`.
- Code decides — `match()` keys on the company the mail names; earlier, sent applications first; ambiguity left for `mail link`. [[Job progress stages]] move forward only; a rejection ends it.
- [[Stream modes]] — `values`, `updates`, `custom`, `messages`, `debug`/`tasks`; several at once give `(mode, chunk)`. Updates of parallel `Send` tasks arrive **as each finishes**, so `jobhunt track` prints each batch immediately.
- [[Custom stream]] — "read 12 new messages" progress lines.
- Mail privacy — metadata first, masked trimmed excerpts, short ids, no body stored or in state.

## In this repo
- [[tracker-graph]] — wiring, `LLM_RETRY`, `error_handler=classify_failed`
- [[tracker-nodes]] — `fetch_mail`, `screen`, `route_classify`, `classify`, `match`, `finish`
- [[tracker-prompts]] — `MailBatch`, `SYSTEM`, `excerpt`, `check`
- [[tracker-rules]] — `screen`, `company_keys`, `same_company`, `match`, `STAGE`
- [[core-mail-store]] — `mail`, `mail_runs`, `job_progress`, `advance`
- [[core-gmail]] — `list_since`, `meta`, `body`
- [[cli]] — `track`, `mail list`, `mail link`, `progress`
- [[Test suite#test_tracker.py]] · graph: [[Tracker (graph)]]

## Gotchas we hit
- **A domain is not a company** — a fallback to a shared sender domain matched the wrong job; now the named company is the only key; ATS and mailbox domains never count.
- **Legal suffixes hide generic names** — names equal only in generic words no longer match.
- **Google's API client isn't thread-safe** — one client per worker thread.
- **Gmail's `after:` has 1-second steps and lists newest first** — read oldest first, restart a minute before the newest read, skip known ids.
- **Budget mid-batch** — checked answers kept, the rest stays `pending`.

## Try it
- [[CLI reference#jobhunt track]] — `--days 14 --no-llm` to see what would be sorted
- [[CLI reference#jobhunt mail list]] (`--all`, `--unmatched`) · [[CLI reference#jobhunt mail link]] · [[CLI reference#jobhunt progress]]
- See [[Runbook - tracking replies]].
- Experiments: disable the re-ask loop; `batch_size` 1 vs 20; let sender names/domains match again.

## ADRs
- [[ADR-037-tracker-rules-batched-llm-code-match]] · [[ADR-038-mail-privacy]] · [[ADR-042-gmail-login]]

## Next chapter
→ [[Ch16-serving-graphs]]

## Related
- [[Learn MOC]]
- [[Tracker (graph)]]
- [[table-mail]]
- [[Privacy model]]
