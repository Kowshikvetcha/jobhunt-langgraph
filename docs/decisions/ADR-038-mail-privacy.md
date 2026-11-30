# ADR-038: Mail is read as little as possible, masked before a model sees it, and not stored

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M8

## Context
The tracker (ADR-037) reads your Gmail. An inbox holds your private life and
other people's personal data (recruiters' names, numbers, signatures). Some
of it must reach an LLM provider to be sorted, and LangSmith traces (ADR-007)
would carry whatever a graph's state holds.

## Options considered
1. **Download everything, store it, send it as is.** Simplest; the worst exposure.
2. **Sort on-device only** (rules, or a local model). No provider sees mail;
   rules alone are too weak (ADR-037), and a local model is out of this project's scope today.
3. **Minimise at every step**: read metadata first, send only what rules
   cannot settle, masked and trimmed; keep almost nothing.

## Decision
Option 3.
- **Metadata first:** `GmailReader.meta()` reads sender, subject, date and
  Gmail's snippet (`format="metadata"`); an ignored mail's body is never downloaded.
- **Only job-related bodies** are read (`body()`), by the classify task itself,
  and never enter graph state or traces (as postings in ADR-011).
- **What the model sees** (`prompts.excerpt`): the sender, subject and the
  first `excerpt_chars` of the body, with your private values
  (`data/private_values.txt`), every e-mail address and phone numbers masked
  (`Masker`: numbered placeholders, unmasked locally in the quote kept for you).
  Mail is identified to the model by short ids (`e1`), not Gmail's.
- **Stored** (`mail` table, local `state/`): sender, subject, snippet, the
  category, company, role and one short quote; never a body.
- Read-only Gmail access (`gmail.readonly` is enough); the token path is
  yours to configure (`[gmail] token_path`); nothing here searches for one.
- `[tracker] llm = false` keeps mail on the machine entirely (it waits, unsorted).

## Consequences
- Recruiters' names inside a body's first lines may still reach the provider
  (only addresses and numbers are masked); the model needs the text to sort it.
- A body cannot be re-read from the database; sorting again reads it from Gmail.

## Links
- `src/jobhunt/core/gmail.py` (`meta`, `body`), `src/jobhunt/tracker/prompts.py` (`excerpt`), `src/jobhunt/core/pii.py` (`Masker`)
- `tests/test_tracker.py::test_the_model_sees_masked_excerpts_only`
- ADR-006 (personal data), ADR-007 (tracing), ADR-011 (postings out of state), ADR-037
