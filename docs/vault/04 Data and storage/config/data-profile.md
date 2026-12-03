---
type: config
tags: [jobhunt/config, jobhunt/triage]
source: src/jobhunt/triage/profile.py, samples/profile.example.md
milestone: M2
aliases: [profile.md, data/profile.md]
---

# data-profile

> **`data/profile.md` — the candidate profile the triage LLM judges fit against (and the answers LLM proposes from). Masked before any model sees it.**

Template: `samples/profile.example.md` (a fictional data engineer).

## Format

Free Markdown. The template's sections: `# Profile`, `## Experience (N years)` with one `###` per role and
bullets, `## Skills` (including a "Not: ..." line for stacks you don't want), `## Projects`, `## Education`,
`## Certifications`. HTML comments (`<!-- -->`) are stripped before use.

Write what a recruiter needs to judge fit; leave out contact details and salary.

## How it is used

- `load_fit_profile(settings)` in [[triage-profile]]: removes comments, replaces every value in [[data-private-values]] with `[redacted]` and every e-mail address with `<email>` (the module docstring says `[redacted]` for both; `core/pii.mask` uses `<email>`), caps the text at 12 000 chars ([[Profile minimisation]], [[ADR-016-profile-minimisation]]).
- The **hash of the masked text** goes into the triage LLM cache key: editing the profile invalidates cached assessments; nothing else does ([[LLM cache database]]).
- [[triage-nodes]] (`assess_fit`, `judge`), [[answers-nodes]] (LLM answer proposals, checked by the judge), [[cli]] `doctor` (length after masking).
- Missing file → `ProfileMissing`; `jobhunt triage` tells you to run `jobhunt init`.

## Related

- [[triage-profile]]
- [[Profile minimisation]]
- [[ADR-016-profile-minimisation]]
- [[Triage (graph)]]
- [[data-private-values]]
- [[data-folder]]
