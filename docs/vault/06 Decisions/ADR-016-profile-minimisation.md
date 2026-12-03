---
type: adr
tags: [jobhunt/adr, jobhunt/triage, jobhunt/privacy]
source: docs/decisions/ADR-016-profile-minimisation.md
milestone: M2
aliases: [ADR-016, "ADR 016", Profile minimisation decision]
---

# ADR-016: The LLM sees a minimised, masked profile

> **A dedicated `data/profile.md` holds only fit-relevant facts; at send time `triage/profile.py` strips template comments and replaces private values and e-mail addresses with `[redacted]`.**

## Status
Accepted · **M2** · 2026-11-29

## Context
- To judge fit the model must read about your experience and skills; that text leaves the machine (to the provider, and to LangSmith if tracing is on).
- It doesn't need your name, contacts, salary, or equal-opportunity answers.

## Decision
- **Option 2.** `data/profile.md` (gitignored) holds summary, experience, skills, projects, education, certifications. Contact details, confirmed answers (salary etc.) and equal-opportunity answers were deliberately **not** copied into it.
- At send time `triage/profile.py` removes template comments and replaces every value from `data/private_values.txt` (name, emails, phones, salary figures, employer) and any e-mail with `[redacted]`.
- The hash of the *masked* text is part of the cache key and the verdict stamp, so editing the profile re-assesses jobs.

## Alternatives considered
| Option | Verdict |
|---|---|
| Send the full résumé/profile | needless exposure |
| **Dedicated minimal profile, masked again at send time** (chosen) | enough to judge, nothing more |
| Only a skills list | too little to judge experience and seniority |

## Consequences / trade-offs
- `jobhunt doctor` reports the masked size and how many values were redacted.
- Location and work authorisation are enforced by **rules**, not the model; add a line to the profile if you want the model to weigh them too.
- The same minimised profile feeds answer proposals and (with reversible masking) tailoring.

## Where in the code
- [[triage-profile]] — loading and masking
- [[core-pii]] — the private values
- [[data-profile]] · [[data-private-values]]
- [[samples-folder]] — `samples/profile.example.md`

## Concepts
- [[Profile minimisation]] — the idea
- [[Reversible masking]] — the M5 variant for text an LLM rewrites
- [[CachePolicy]] — the masked hash in the key

## Related ADRs
- [[ADR-006-personal-data]] — the data boundary
- [[ADR-007-tracing]] — the other place text leaves the machine
- [[ADR-022-facts-and-sensitive-answers]] — facts never go to the LLM
- [[ADR-027-reversible-masking]] — numbered placeholders for rewrites

## Related
- [[Decisions MOC]]
- [[Privacy model]]
- [[Ch05-llm-nodes]]
- [[Triage (graph)]]
