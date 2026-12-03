---
type: module
tags: [jobhunt/module, jobhunt/tailor, jobhunt/llm]
source: src/jobhunt/tailor/prompts.py
milestone: M5
aliases: [tailor/prompts.py, jobhunt.tailor.prompts, Draft, FactCheck]
---

# tailor-prompts

> **Prompts and output schemas for the two LLM steps of tailoring: a cited rewrite (role `smart`) and a per-item fact check (role `judge`).**

## Purpose

The citations are what make checking possible: code can verify that numbers, tools and private values in a bullet appear in the bullets it cites ([[tailor-checks]]), and the judge only compares each bullet with its own sources, not the whole résumé. Both models see the **masked** master (private values as `[private-N]`) and never the header (name, contact details).

## Where it sits

Used by `rewrite` and `check` in [[tailor-nodes]]; `has_term` from [[tailor-select]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `PROMPT_VERSION` | const | `"tailor-v1"` |
| `RULES` | const | the master is the only source of facts; may reorder, rephrase, shorten, merge bullets of one role, drop weak ones; never add tools, numbers, employers, titles, dates, outcomes or stronger ownership; per-role bullet bounds and word limit; cite same-role ids; summary 2-3 sentences citing `s1` / bullets / `skills`; keep placeholders |
| `DraftBullet`, `DraftRole`, `Draft` | pydantic | `text` + `sources`; `role_id` + bullets; `summary`, `summary_sources`, `roles`, `notes` |
| `ItemVerdict`, `FactCheck` | pydantic | per item: `id`, `supported`, `problem`; the list of verdicts |
| `master_block(master)` | function | the master as `SUMMARY [s1]`, `ROLE r1` with `[r1.b1]` lines, `SKILLS [skills]` |
| `draft_block(draft)` | function | a previous draft with its sources, for revision |
| `rewrite_messages(...)` | function | job, trimmed JD, keywords, which keywords the master already mentions, the master; from round 2 also the previous draft and the findings to fix |
| `JUDGE_RULES` | const | strict fact-checker: unsupported tools, numbers, ownership, scope ("company-wide", "end-to-end", "production"), merged claims; when unsure, NOT supported |
| `check_messages(items, sources)` | function | each item with its cited source lines |

## Design decisions

[[ADR-024-tailor-evaluator-optimizer]] · [[ADR-027-reversible-masking]] · [[ADR-003-model-roles]]

## Concepts used

[[Structured output]] · [[Citations]] · [[LLM-as-judge]] · [[Evaluator-optimizer]] · [[Prompt version]] · [[Model roles]] · [[Reversible masking]]

## Libraries

[[lib-langchain]] · [[lib-pydantic]]

## Tests

[[Test suite#test_tailor_graph.py]]

## Gotchas

- `# LEARN:` the optimizer half: the writer gets its own previous draft back with the evaluator's findings and fixes only those.

## Related

[[pkg-tailor]] · [[tailor-nodes]] · [[tailor-checks]] · [[tailor-resume]] · [[Ch11-workflow-patterns]] · [[Ch05-llm-nodes]]
