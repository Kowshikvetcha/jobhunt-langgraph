---
type: config
tags: [jobhunt/config, jobhunt/tailor]
source: src/jobhunt/tailor/resume.py, samples/resume.example.md
milestone: M5
aliases: [resume_source.md, data/resume_source.md, master résumé]
---

# data-resume-source

> **`data/resume_source.md` — your master résumé: the ONLY source of facts for tailoring. The tailor reorders and rephrases what is here and nothing else.**

Template: `samples/resume.example.md` (fictional). Path `Paths.resume_source` ([[core-settings]]).

## Required shape (parsed by [[tailor-resume]])

| Part | Shape | Id / handling |
|---|---|---|
| Header | `# Name` + contact lines | **never sent to an LLM**; copied as is |
| `## Professional Summary` | one paragraph | id `s1` (rewritable) |
| `## Work Experience` | one `### Title — Employer, Place (dates)` per role, one fact per `- ` bullet | roles `r1, r2, ...`, bullets `r1.b1, ...` (rewritable) |
| `## Technical Skills` | `- **Group:** a, b, c` | reordered, never rewritten |
| other sections (Education, ...) | anything | copied as they are |

## How it is used

- `master_view()` gives every summary and bullet a stable id and **masks** private values with numbered placeholders (`core/pii.Masker`, [[Reversible masking]], [[ADR-027-reversible-masking]]); the real values return only when files are written ([[tailor-render]]).
- The LLM (`smart`) cites ids; code checks and the judge verify every rewritten line against this file ([[Citations]], [[ADR-024-tailor-evaluator-optimizer]]).
- Its sha is stored at the start of a run; if the file changes mid-run, `render` falls back to the current file, reordered ([[tailor-nodes]]).
- Output goes to the [[Artifacts folder]] with a `.diff` against this file.

## Related

- [[tailor-resume]]
- [[Tailor (subgraph)]]
- [[data-projects]]
- [[Reversible masking]]
- [[ADR-024-tailor-evaluator-optimizer]]
- [[data-folder]]
