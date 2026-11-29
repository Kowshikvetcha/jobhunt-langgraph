# ADR-014: Triage is rules first; the LLM extracts facts and code decides; a judge only for borderline jobs

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M2

## Context
~19,400 postings per sweep, a daily LLM budget of $2, and decisions you must
be able to audit ("why was this skipped?"). The old rules-only system was
cheap but couldn't read meaning. An LLM on every posting would cost dollars a
day and give scores nobody can check.

## Options considered
1. **Rules only** (old system).
2. **LLM only**: every posting to the model, which returns a verdict.
3. **Funnel:** rules first (free), the LLM only on survivors, and the model returning *facts* (requirements, met/partial/no, evidence, dealbreakers) instead of a verdict. A deterministic score and thresholds decide. A second model checks only the borderline band.

## Decision
Option 3.
- Title gate on every job, then the ported gates (location, work mode, years, keyword score).
- Survivors go to the `fast` role with structured output (`FitAssessment`).
- Score = 100 × (0.8 must-have coverage + 0.2 nice-to-have), capped at 25 by a dealbreaker. Then: ≥ `qualify_at` (70) → qualified; < `skip_below` (45) → skipped; in between → the `judge` role. Its recommendation is final; if the judge is disabled, the job goes to you.
- Writer and judge share one `RUBRIC` text (lesson from M0).
- Dealbreakers are a *closed list* of six kinds (clearance, citizenship or work authorisation, licence, degree level, language, ≥ 3 extra years). Open wording was over-applied twice during tuning (chapter 05).

## Consequences
- First full run: 19,383 → 36 LLM-assessed → 22 qualified, 18 for you, for ~$0.25. Later daily runs only see new and pending jobs.
- Every verdict is explainable: `jobhunt show <id>` lists each requirement with its evidence, plus the judge's corrections.
- The keyword floor (`min_stack_score`) also limits what the LLM ever sees. Lowering it lets the LLM rescue keyword misses, at a cost.
- A labelled sample set (`samples/triage_eval.jsonl`, `jobhunt eval-triage`) guards prompt changes until the LangSmith evaluations in M10.

## Links
- https://docs.langchain.com/oss/python/langchain/structured-output
- https://docs.langchain.com/oss/python/langgraph/workflows-agents (evaluator-optimizer)
- `src/jobhunt/triage/`, `docs/learn/05-llm-nodes.md`
