---
type: module
tags: [jobhunt/module, jobhunt/tailor, jobhunt/rules]
source: src/jobhunt/tailor/select.py
milestone: M5
aliases: [tailor/select.py, jobhunt.tailor.select, top_keywords, select_projects, stack_line, TECH_TERMS]
---

# tailor-select

> **The deterministic half of tailoring: rank the job's keywords, choose projects, build the core-stack line, reorder bullets. Free, repeatable, unable to invent.**

## Purpose

Everything here only ranks or reorders what your master résumé and `data/projects.json` already say (ported from the old pipeline). It is also the whole of tailoring when no LLM is used (the baseline).

## Where it sits

Used by [[tailor-nodes]] (`load_master`, `render`), [[tailor-checks]] (`TECH_TERMS`, `has_term`, `baseline_order`), [[tailor-prompts]] (`has_term`), and [[answers-resolvers]] (`TECH_TERMS` to recognise real technology names when tolerating typos).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `STOP`, `GENERIC` | const | words never counted as keywords |
| `TECH_TERMS` | const | a generic technology vocabulary used to rank keywords and spot added terms (claims nothing about you) |
| `term_re`, `has_term`, `term_freq` | function | whole-word, case-insensitive matching ("rag" ≠ "leverage", "spark" ≠ "pyspark") |
| `top_keywords(jd, vocabulary, n)` | function | known terms by frequency (ties: earliest), topped up with the JD's most frequent plain words |
| `coverage(text, keywords)` | function | matched / total / missing |
| `stack_line(jd, skills)` | function | "**Core stack for this role:** …" from skills you list that the job mentions (3-6 terms), else None |
| `keyword_hits`, `baseline_order` | function | bullets with the most keyword hits first, your order on ties |
| `DEFAULT_GENERIC_TAGS`, `DEFAULT_MAX_PROJECTS` (2), `GENERIC_TAG_WEIGHT`, `REPEAT_BONUS`, `REPEAT_CAP` | const | project scoring |
| `load_projects(path)` | function | `{projects, generic_tags, max_projects}`; empty on any error |
| `project_score(jd, project, generic)` | function | a project scores only if a **specific** tag matches; generic tags only break ties; repeats add a little |
| `select_projects(jd, catalogue)` | function | at most `max_projects`, most relevant first |
| `project_bullet(project)` | function | `**Title** — desc [link]` |

## Design decisions

[[ADR-024-tailor-evaluator-optimizer]] · [[ADR-014-rules-first-llm-facts]]

## Concepts used

[[Rules-first funnel]] · [[Evaluator-optimizer]]

## Libraries

[[lib-python-stdlib]]

## Config and data

[[data-projects]] · [[config-settings]] (`[tailor] keywords`)

## Tests

[[Test suite#test_tailor_rules.py]] · [[Test suite#test_setup.py]]

## Gotchas

- Tags nearly every job mentions (generic tags) can rank a project but never put it on a résumé by themselves; `generic_tags` in the projects file replaces the default list.

## Related

[[pkg-tailor]] · [[tailor-nodes]] · [[tailor-checks]] · [[data-projects]] · [[answers-resolvers]] · [[Ch11-workflow-patterns]]
