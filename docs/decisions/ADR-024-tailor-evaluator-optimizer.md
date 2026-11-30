# ADR-024: Tailoring is an evaluator-optimizer loop over cited drafts, checked rules-first, failing items reverted

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M5

## Context
Each application should carry a résumé shaped for the job. The old pipeline
only reordered bullets by keyword hits (safe, weak). An LLM rewrites far
better but invents: tools the job wants, stronger ownership, bigger numbers.
One invented claim on a résumé is worse than no tailoring. The project's rule
everywhere else is "never guess": the same must hold here, at a cost of a few
cents per résumé within the daily budget (ADR-008).

## Options considered
1. **Keep the rules-only reorder.** Never wrong, rarely helpful.
2. **One LLM rewrite, no check.** Best prose, unbounded risk.
3. **Rewrite + judge, ship the last draft** even if the judge still objects. Bounded cost, unbounded risk at the end of the loop.
4. **Rewrite with citations → rules → judge → bounded loop with feedback → revert whatever still fails** to the master wording.

## Decision
Option 4, as the `tailor` subgraph.
- **Rules where rules suffice** (ported from the old `jh/tailor.py`): keyword ranking, project choice (specific tag, max 2), the core-stack line and the baseline order stay deterministic. The LLM writes only the summary and experience bullets.
- The writer (role `smart`) returns structured output in which every bullet **cites** master bullet ids of the **same role**; the summary cites any ids.
- `check` runs **code rules first** (structure, citations, numbers, tech terms in the cited bullets, job keywords present somewhere in the résumé, private placeholders, length) and calls the **judge** (role `judge`) only if they pass, for inflation, widened scope and merged claims.
- Findings go back to the writer with its previous draft; `max_rounds` (default 2) is copied into state at the start.
- After the last round, `compose` reverts each failing item to the bullets it cited (topping up a role to its minimum from your best remaining bullets). The judge is fail-closed: a missing verdict fails the item; an unreadable verdict fails all.
- No LLM (setting off, no JD, budget reached, unreadable draft) → the **baseline**: your bullets, keyword order. The status says which: `tailored`, `tailored_with_reverts`, `baseline`, `missing`.

## Consequences
- Nothing unchecked reaches a résumé; the worst case is your own wording.
- A real run cost $0.0146 (one round, two calls). A draft that fails the rules costs no judge call.
- Strict term rules sometimes reject a fair synonym ("Spark" for "PySpark"); the writer is told and uses the master's word, or the bullet is reverted.
- The rules need the master résumé in a fixed Markdown shape (`samples/resume.example.md`).

## Links
- https://docs.langchain.com/oss/python/langgraph/workflows-agents
- `src/jobhunt/tailor/` (graph, nodes, checks, prompts, select)
- `tests/test_tailor_rules.py`, `tests/test_tailor_graph.py`, `docs/learn/11-workflow-patterns.md`
