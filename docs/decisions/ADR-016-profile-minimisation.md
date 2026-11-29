# ADR-016: The LLM sees a minimised, masked profile

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M2

## Context
To judge fit, the model must read about your experience and skills. That text
leaves your machine (to the model provider, and to LangSmith if tracing is on).
It doesn't need your name, contact details, salary, or answers to
equal-opportunity questions.

## Options considered
1. **Send the full résumé / profile** as is.
2. **A dedicated `data/profile.md` holding fit-relevant facts only**, masked again at send time.
3. **Only a skills list.** Too little to judge experience and seniority.

## Decision
Option 2.
- `data/profile.md` (gitignored) holds summary, experience, skills, projects, education and certifications. The user's copy was built from the old project's résumé and profile; contact details, confirmed answers (salary etc.) and equal-opportunity answers were deliberately **not** copied.
- At send time, `triage/profile.py` removes template comments and replaces every value from `data/private_values.txt` (name, emails, phones, salary figures, employer) and any email address with `[redacted]`.
- The hash of the *masked* text is part of the cache key and the verdict stamp, so editing the profile re-assesses jobs.

## Consequences
- `jobhunt doctor` reports the masked size and how many values were redacted.
- Location and work authorisation are enforced by the rules, not by the model. If you want the model to weigh them too, add a line about your work authorisation to the profile.
- The same minimised profile will feed tailoring (M5).

## Links
- `src/jobhunt/triage/profile.py`, `samples/profile.example.md`
- ADR-006 (personal data), ADR-007 (tracing)
