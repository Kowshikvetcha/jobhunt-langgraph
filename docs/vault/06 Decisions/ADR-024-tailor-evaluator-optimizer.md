---
type: adr
tags: [jobhunt/adr, jobhunt/tailor, jobhunt/llm]
source: docs/decisions/ADR-024-tailor-evaluator-optimizer.md
milestone: M5
aliases: [ADR-024, "ADR 024", Tailor evaluator-optimizer decision]
---

# ADR-024: Tailoring is an evaluator-optimizer loop over cited drafts, checked rules-first, failing items reverted

> **The `smart` writer returns bullets that cite master bullet ids; `check` runs code rules, then the `judge`; findings loop back for at most `max_rounds`; whatever still fails reverts to your own wording.**

## Status
Accepted · **M5** · 2026-11-30

## Context
- Each application should carry a résumé shaped for the job. The old pipeline only reordered bullets by keyword hits (safe, weak).
- An LLM rewrites far better but invents: tools the job wants, stronger ownership, bigger numbers. One invented claim is worse than no tailoring.

## Decision
**Option 4**, as the `tailor` subgraph:
- **Rules where rules suffice** (ported from the old tailor): keyword ranking, project choice (specific tag, max 2), the core-stack line and the baseline order stay deterministic. The LLM writes only the summary and experience bullets.
- The writer returns structured output where every bullet **cites** master bullet ids of the **same role**; the summary may cite any ids.
- `check` runs **code rules first** (structure, citations, numbers, tech terms in the cited bullets, job keywords present somewhere, private placeholders, length) and calls the **judge** only if they pass (inflation, widened scope, merged claims).
- Findings go back to the writer with its previous draft; `max_rounds` (default 2) is copied into state at start.
- After the last round `compose` reverts each failing item to the bullets it cited. The judge is fail-closed: a missing verdict fails the item; an unreadable verdict fails all.
- No LLM (setting off, no JD, budget reached, unreadable draft) → the **baseline**. Status: `tailored`, `tailored_with_reverts`, `baseline`, `missing`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Keep the rules-only reorder | never wrong, rarely helpful |
| One LLM rewrite, no check | best prose, unbounded risk |
| Rewrite + judge, ship the last draft anyway | bounded cost, unbounded risk at the end |
| **Cited drafts → rules → judge → bounded loop → revert failures** (chosen) | nothing unchecked ships |

## Consequences / trade-offs
- Nothing unchecked reaches a résumé; the worst case is your own wording.
- A real run cost $0.0146 (one round, two calls); a draft failing the rules costs no judge call.
- Strict term rules sometimes reject a fair synonym ("Spark" for "PySpark"); the writer is told and uses the master's word, or the bullet reverts.
- The rules need the master résumé in a fixed Markdown shape (`samples/resume.example.md`).

## Where in the code
- [[tailor-graph]] — the loop as a conditional edge
- [[tailor-nodes]] — `load_master`, `rewrite`, `check`, `route_after_check`, `compose`, `render`
- [[tailor-checks]] — `check_draft`, `repair`, `baseline_final`
- [[tailor-prompts]] — `Draft` with citations, `FactCheck`
- [[tailor-select]] — the ported deterministic rules
- [[Test suite#test_tailor_rules.py]] · [[Test suite#test_tailor_graph.py]]

## Concepts
- [[Evaluator-optimizer]] · [[Citations]] · [[Fail closed]]
- [[LLM-as-judge]] · [[Structured output]] · [[Model roles]]

## Related ADRs
- [[ADR-025-pdf-and-artifacts]] — rendering the result
- [[ADR-026-subgraph-called-from-node]] — how the application calls it
- [[ADR-027-reversible-masking]] — what the writer sees
- [[ADR-008-llm-budget]] — the cost ceiling

## Related
- [[Decisions MOC]]
- [[Ch11-workflow-patterns]]
- [[Tailor (subgraph)]]
- [[CLI reference#jobhunt tailor]]
