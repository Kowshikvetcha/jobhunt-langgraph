---
type: module
tags: [jobhunt/module, jobhunt/tailor, jobhunt/privacy]
source: src/jobhunt/tailor/resume.py
milestone: M5
aliases: [tailor/resume.py, jobhunt.tailor.resume, master_view, parse_md, render_md, safe_name, relpath]
---

# tailor-resume

> **Your master résumé (`data/resume_source.md`) as id-tagged, masked data the tailor can work on, and back to Markdown.**

## Purpose

The master is plain Markdown in a fixed shape (template `samples/resume.example.md`): a header (name, contact; never sent to an LLM), `## Professional Summary` (id `s1`), `## Work Experience` with one `### role` heading per role (ids `r1`, `r2`, …) and `- bullet` lines (`r1.b1`, …), `## Technical Skills` as `- **Group:** a, b, c` (never rewritten), other sections copied as they are. `master_view` gives every summary and bullet a stable id and masks private values with numbered placeholders; real values return only when files are written.

## Where it sits

Used by [[tailor-nodes]] (load, render), [[tailor-checks]] and [[tailor-prompts]] (`source_texts`); `safe_name` and `relpath` are reused by [[apply-nodes]] and [[apply-submit]] for artifact paths. Masking via `Masker` from [[core-pii]]; paths from [[core-settings]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `SUMMARY_TITLES`, `EXPERIENCE_TITLES` | const | accepted section titles |
| `MasterMissing` | exception | no master résumé file |
| `parse_md(md)` | function | header + sections (title, intro, bullets, subs); HTML comments removed |
| `render_md(doc)` | function | the inverse |
| `find_section(doc, titles)` | function | first section whose title starts with one of `titles` |
| `resume_skills(doc)` | function | skill terms from "skill" sections, de-duplicated |
| `load_master_text(settings)` | function | reads the file or raises `MasterMissing` |
| `masker_for(settings)` | function | a `Masker` over `data/private_values.txt` |
| `master_view(md, masker)` | function | `{sha, summary, roles, skills, text}`, masked in a fixed order; raises if there is no experience section with roles |
| `source_texts(master)` | function | id → masked text for every citable item (`s1`, `r1.b1`, …, `skills`) |
| `safe_name(text, fallback)` | function | filename-safe on Windows |
| `relpath(path, root)` | function | repo-relative POSIX path when possible |

## Design decisions

[[ADR-027-reversible-masking]] · [[ADR-024-tailor-evaluator-optimizer]] · [[ADR-006-personal-data]]

## Concepts used

[[Reversible masking]] · [[Citations]] · [[Profile minimisation]]

## Libraries

[[lib-python-stdlib]]

## Config and data

[[data-resume-source]] · [[data-private-values]] · [[samples-folder]]

## Tests

[[Test suite#test_tailor_rules.py]] · [[Test suite#test_setup.py]]

## Gotchas

- The masking order is fixed (summary, then each role heading and its bullets), so the same file always yields the same placeholders: `render` rebuilds the masker instead of storing the mapping in state.
- Masking quality depends on `data/private_values.txt` listing the values.

## Related

[[pkg-tailor]] · [[tailor-nodes]] · [[tailor-checks]] · [[core-pii]] · [[data-resume-source]] · [[Ch11-workflow-patterns]]
