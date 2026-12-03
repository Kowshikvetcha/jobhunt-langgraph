---
type: module
tags: [jobhunt/module, jobhunt/tailor, jobhunt/rules]
source: src/jobhunt/tailor/checks.py
milestone: M5
aliases: [tailor/checks.py, jobhunt.tailor.checks, check_draft, repair, baseline_final]
---

# tailor-checks

> **The rules half of the evaluator, and the repair that puts every failing item back in your own wording.**

## Purpose

Because every bullet cites the master bullets it states, code can verify a lot for free and with certainty. The judge LLM (`check` in [[tailor-nodes]]) runs only when these rules find nothing, for what code cannot see (inflated ownership, widened scope, merged claims). When the loop ends with problems left, `repair` reverts each failing item, so nothing unchecked ever reaches the résumé.

## Where it sits

Called by `check` and `compose` in [[tailor-nodes]]. Uses `PLACEHOLDER_RE` from [[core-pii]], `source_texts` from [[tailor-resume]], `TECH_TERMS`, `baseline_order`, `has_term` from [[tailor-select]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `NUMBER_RE`, `_norm_number`, `_numbers` | const / helper | numbers in a text, normalised ("1,000" = "1000", "4.0" = "4"), placeholders excluded |
| `SUMMARY_WORD_FACTOR` | const | the summary may be twice a bullet's word limit |
| `problem(item, kind, message)` | function | a finding `{item, kind, message}` |
| `_content_checks` | helper | empty; a number its sources lack; a term its sources lack; a placeholder from elsewhere; too long |
| `check_draft(draft, master, ...)` | function | every rule violation; `[]` = passes |
| `draft_items(draft)` | function | summary + bullets as items for the judge (the summary always cites `s1`) |
| `_bullet_status` | helper | `kept` (one source, same text) or `rewritten` |
| `baseline_final(master, keywords)` | function | your summary and bullets, reordered by keyword hits (no LLM) |
| `repair(draft, master, problems, ...)` | function | failing summary → master summary; failing / missing role → your bullets in keyword order; failing bullet → its cited bullets verbatim; roles topped up to the minimum; returns (final, reverted ids) |

## Rules in `check_draft`

| Kind | Rule |
|---|---|
| `citation` | summary cites only known ids; each bullet cites ≥ 1 bullet **of its own role** (no borrowing between employers) |
| `structure` | every master role present once, no unknown role; bullets between `min(min_bullets, master count)` and the master count |
| `number` | no number its cited sources lack (the summary: only from what it cites or `s1`) |
| `term` | a known tech term must be in the cited sources; another job keyword must at least appear somewhere in your résumé (the summary may use anything the résumé states) |
| `private` | no `[private-N]` placeholder its sources lack |
| `length` | at most `max_bullet_words` (summary twice that) |
| `empty` | no empty item |

The judge step adds kinds `judge` (unsupported or no verdict) and `unchecked` (judge unavailable).

## Design decisions

[[ADR-024-tailor-evaluator-optimizer]] · [[ADR-027-reversible-masking]]

## Concepts used

[[Evaluator-optimizer]] · [[Citations]] · [[Fail closed]] · [[Rules-first funnel]] · [[Reversible masking]]

## Libraries

[[lib-python-stdlib]]

## Tests

[[Test suite#test_tailor_rules.py]] · [[Test suite#test_tailor_graph.py]]

## Gotchas

- `"40".rstrip("0")` is `"4"`: zeros are stripped only after a decimal point (a "40%" test caught it).
- Whole words cut both ways: "Spark" for a source saying "PySpark" is flagged on purpose; the writer is told to use your word.
- A listed skill is not evidence: a term under Technical Skills does not let a role's bullet claim it; the summary is the exception.

## Related

[[pkg-tailor]] · [[tailor-nodes]] · [[tailor-prompts]] · [[tailor-select]] · [[tailor-resume]] · [[Ch11-workflow-patterns]]
