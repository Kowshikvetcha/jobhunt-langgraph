---
type: config
tags: [jobhunt/config, jobhunt/privacy]
source: src/jobhunt/core/pii.py, samples/private_values.example.txt, scripts/pii_guard.py
milestone: M0
aliases: [private_values.txt, data/private_values.txt]
---

# data-private-values

> **`data/private_values.txt` — the list of personal values that must never leave the machine: blocked in commits, masked in traces and LLM prompts.**

Template: `samples/private_values.example.txt` — headings and fictional "e.g." lines, all commented out.
`jobhunt init` creates the file from the template's **comments only** ([[core-setup]]).

## Format

- One value per line, written exactly as it appears in text; **no labels** ("Phone: ..." would make the label part of the value).
- Lines starting with `#` are ignored, and so are values shorter than 4 characters (`MIN_LEN`).
- Case-insensitive. Numbers of 7+ digits match whatever separators are used (thousands groupings, spaces); a phone matches with or without its country code.
- Everything else is exact text, so list each spelling you use.
- Sections in the template: name variants, e-mail addresses (incl. git author e-mail), phone numbers, home address lines, salary in every format, online profiles, date of birth (only if forms ask), anything else (e.g. current employer).
- **Never** passwords or API keys (those live in [[env-file]]) and never government ID numbers.
- Prefer specific values: a common word would block ordinary commits and hide useful text in traces.

## Who reads it

| Reader | Effect |
|---|---|
| `scripts/pii_guard.py` (pre-commit) | refuses any commit containing a value ([[Pre-commit and PII guard]]) |
| [[core-tracing]] | replaces values with `<private>` (and e-mail addresses with `<email>`) in LangSmith traces ([[ADR-007-tracing]]) |
| [[triage-profile]] | `[redacted]` in the profile before the fit LLM |
| [[tailor-resume]] | numbered placeholders, restored on render ([[Reversible masking]]) |
| [[tracker-nodes]] | masks mail excerpts before the LLM ([[ADR-038-mail-privacy]]) |
| [[cli]] `doctor` | reports how many values are loaded |

Loading and pattern building live in [[core-pii]] (`load_private_values`, `literal_patterns`, `mask`, `Masker`); generic e-mail addresses are also masked, except example/test domains.

## Related

- [[core-pii]]
- [[Pre-commit and PII guard]]
- [[Privacy model]]
- [[ADR-006-personal-data]]
- [[Reversible masking]]
- [[data-folder]]
