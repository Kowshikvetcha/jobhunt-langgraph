---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/privacy]
source: src/jobhunt/core/pii.py, src/jobhunt/tailor/nodes.py, src/jobhunt/tracker/prompts.py
milestone: M5
aliases: [Masker, "[private-1]", placeholder, unmask]
---
# Reversible masking

> **In one sentence:** `core.pii.Masker` replaces each private value with a numbered placeholder (`[private-1]`) before text reaches an LLM, and `unmask` puts the values back into the model's output.

## Why it matters here
A rewrite needs your employer names back in the result; a fixed `[redacted]` token cannot be undone. Numbered placeholders also let a rule spot a bullet that moved one employer into another role ([[ADR-027-reversible-masking]]).

## How jobhunt uses it
- `Masker` in [[core-pii]]: built from [[data-private-values]] patterns plus an e-mail regex; same value → same placeholder within one résumé.
- Tailor ([[tailor-nodes]]): state holds only masked text; `render` rebuilds the masker from the file and unmasks when writing. The header (name, contacts) is never sent at all.
- [[tailor-checks]]: a bullet using a placeholder its sources lack fails.
- Tracker ([[tracker-prompts]] `excerpt`): mail excerpts are masked, plus phone numbers.

## The shape
```python
m = Masker(patterns)
m.mask("Data Engineer — Example Ltd")   # -> "Data Engineer — [private-1]"
m.unmask("... at [private-1]")          # -> "... at Example Ltd"
```

## Gotchas
- Triage uses one-way masking instead ([[Profile minimisation]]); traces use `mask` too ([[LangSmith tracing]]).
- The masker lives in no state: only masked text is checkpointed.

## Learn more
[[Ch11-workflow-patterns]] · [[ADR-027-reversible-masking]] · [[ADR-006-personal-data]]

## Related
[[Profile minimisation]] · [[Privacy model]] · [[Citations]] · [[core-pii]] · [[Pre-commit and PII guard]]
