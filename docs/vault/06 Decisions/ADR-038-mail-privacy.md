---
type: adr
tags: [jobhunt/adr, jobhunt/tracker, jobhunt/privacy]
source: docs/decisions/ADR-038-mail-privacy.md
milestone: M8
aliases: [ADR-038, "ADR 038", Mail privacy decision]
---

# ADR-038: Mail is read as little as possible, masked before a model sees it, and not stored

> **Metadata first (ignored mail never downloaded); only job-related bodies read, by the classify task itself; the model sees a trimmed excerpt with private values, e-mails and phones masked; the DB keeps sender, subject, snippet, category and one short quote — never a body.**

## Status
Accepted · **M8** · 2026-11-30

## Context
- The tracker reads your Gmail: your private life and other people's personal data (recruiters' names, numbers, signatures).
- Some of it must reach an LLM provider to be sorted, and traces would carry whatever graph state holds.

## Decision
- **Metadata first:** `GmailReader.meta()` reads sender, subject, date and snippet (`format="metadata"`).
- **Only job-related bodies** are read (`body()`), by the classify task, and never enter graph state or traces.
- **What the model sees** (`prompts.excerpt`): sender, subject and the first `excerpt_chars` of the body, with private values, every e-mail and phone numbers masked by `Masker` (unmasked locally in the quote kept for you). Mail is identified by short ids (`e1`), not Gmail's.
- **Stored** (`mail` table, local): sender, subject, snippet, category, company, role, one short quote.
- Read-only access; the token path is yours to configure.
- `[tracker] llm = false` keeps mail entirely on the machine.

## Alternatives considered
| Option | Verdict |
|---|---|
| Download, store and send everything | worst exposure |
| Sort on-device only (rules or a local model) | rules too weak; a local model out of scope today |
| **Minimise at every step** (chosen) | send only what rules can't settle, masked and trimmed |

## Consequences / trade-offs
- Recruiters' names in a body's first lines may still reach the provider (only addresses and numbers are masked).
- A body can't be re-read from the DB; sorting again reads it from Gmail.

## Where in the code
- [[core-gmail]] — `meta`, `body`, `list_since`
- [[tracker-prompts]] — `excerpt`
- [[core-pii]] — `Masker`
- [[tracker-nodes]] — `classify` reads bodies itself
- [[table-mail]]
- [[Test suite#test_tracker.py]] — `test_the_model_sees_masked_excerpts_only`

## Concepts
- [[Reversible masking]] · [[Profile minimisation]] · [[LangSmith tracing]]

## Related ADRs
- [[ADR-006-personal-data]] · [[ADR-007-tracing]] · [[ADR-011-postings-out-of-state]] · [[ADR-037-tracker-rules-batched-llm-code-match]]

## Related
- [[Decisions MOC]]
- [[Privacy model]]
- [[Ch15-classification-streaming]]
- [[Tracker (graph)]]
