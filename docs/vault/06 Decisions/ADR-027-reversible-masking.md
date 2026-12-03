---
type: adr
tags: [jobhunt/adr, jobhunt/tailor, jobhunt/privacy]
source: docs/decisions/ADR-027-reversible-masking.md
milestone: M5
aliases: [ADR-027, "ADR 027", Reversible masking decision]
---

# ADR-027: Reversible masking for text an LLM rewrites; the résumé header is never sent

> **`core.pii.Masker` swaps each distinct private value for a numbered placeholder (`[private-1]`) and restores it after the model answers; the master résumé is masked in a fixed order so `render` can rebuild the Masker from the file.**

## Status
Accepted · **M5** · 2026-11-30

## Context
- Triage and answers mask with a fixed token: the model only judges, nothing has to come back.
- In tailoring the model's output *becomes* the résumé, and headings or bullets may name an employer listed in `data/private_values.txt`. A fixed token can't be put back; sending real values breaks [[ADR-016-profile-minimisation]].

## Decision
- **Option 3:** numbered placeholders.
- `mask()` replaces each distinct value (case-insensitive, numbers in any spelling, e-mail addresses) with a stable placeholder; `unmask()` restores them.
- The master is masked in a fixed order (summary, then each role heading and its bullets), so the same file always yields the same placeholders — `render` rebuilds the Masker instead of storing the mapping in state.
- The header (name, contact lines) is never sent at all.
- A rule rejects any rewritten item using a placeholder its cited sources lack (a value cannot move to another role).
- If the master file changes mid-run (hash differs), `render` uses the current file's baseline rather than a draft citing old lines.

## Alternatives considered
| Option | Verdict |
|---|---|
| Send unmasked text | private values reach the provider and traces |
| Fixed token, forbid it in output | any bullet naming a private value could never be rewritten |
| **Numbered placeholders, restored after** (chosen) | private and reversible |

## Consequences / trade-offs
- Graph state and checkpoints hold only masked résumé text; real values exist only in files under `state/artifacts/`.
- Masking quality still depends on `data/private_values.txt` listing the values.

## Where in the code
- [[core-pii]] — `Masker`
- [[tailor-resume]] — `master_view`
- [[tailor-checks]] — the placeholder rule
- [[tailor-nodes]] — `render` rebuilds and unmasks
- [[Test suite#test_tailor_rules.py]] — `test_masker_is_consistent_and_reversible`

## Concepts
- [[Reversible masking]] · [[Profile minimisation]] · [[Citations]]

## Related ADRs
- [[ADR-006-personal-data]] — the private-values list
- [[ADR-016-profile-minimisation]] — the fixed-token variant
- [[ADR-024-tailor-evaluator-optimizer]] — the writer that receives masked text
- [[ADR-038-mail-privacy]] — the Masker reused for mail

## Related
- [[Decisions MOC]]
- [[Ch11-workflow-patterns]]
- [[Privacy model]]
- [[Tailor (subgraph)]]
