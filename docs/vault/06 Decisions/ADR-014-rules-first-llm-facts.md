---
type: adr
tags: [jobhunt/adr, jobhunt/triage, jobhunt/llm]
source: docs/decisions/ADR-014-rules-first-llm-facts.md
milestone: M2
aliases: [ADR-014, "ADR 014", Triage funnel decision]
---

# ADR-014: Triage is rules first; the LLM extracts facts and code decides; a judge only for borderline jobs

> **Free rules cut ~19,400 postings to a few dozen; the `fast` model returns structured *facts* (requirements met / partial / no, evidence, dealbreakers); a code score and thresholds decide; the `judge` checks only the 45–69 band.**

## Status
Accepted · **M2** · 2026-11-29

## Context
- ~19,400 postings per sweep, a $2 daily LLM budget, and verdicts that must be auditable ("why was this skipped?").
- Rules alone can't read meaning; an LLM on every posting costs dollars a day and gives scores nobody can check.

## Decision
- Title gate on every job, then the ported gates (location, work mode, years, keyword score).
- Survivors go to `fast` with structured output (`FitAssessment`).
- **Score** = 100 × (0.8 × must-have coverage + 0.2 × nice-to-have), capped at 25 by any dealbreaker. ≥ `qualify_at` (70) → qualified; < `skip_below` (45) → skipped; in between → `judge`, whose recommendation is final (judge disabled → the job comes to you).
- Writer and judge share one `RUBRIC` text (an M0 lesson).
- Dealbreakers are a **closed list of six kinds** (clearance, citizenship/work authorisation, licence, degree level, language, ≥ 3 extra years) — open wording was over-applied twice during tuning.

## Alternatives considered
| Option | Verdict |
|---|---|
| Rules only (old system) | cheap and auditable, blind to meaning |
| LLM only (model returns a verdict) | costly, unauditable |
| **Funnel: rules → LLM facts → code verdict → judge on borderline** (chosen) | cheap, explainable |

## Consequences / trade-offs
- First full run: 19,383 → 36 LLM-assessed → 22 qualified, 18 for you, ~$0.25. Later daily runs only see new and pending jobs.
- Every verdict is explainable: `jobhunt show <id>` lists each requirement, its evidence and the judge's corrections.
- The keyword floor (`min_stack_score`) also limits what the LLM ever sees; lowering it lets the LLM rescue keyword misses, at a cost.
- A labelled sample set (`samples/triage_eval.jsonl`, `jobhunt eval-triage`) guards prompt changes (LangSmith evals arrive in M10).

## Where in the code
- [[triage-rules]] — the gates
- [[triage-nodes]] — `select_jobs`, `apply_rules`, `assess_fit`, `review`, `judge`, `finish`
- [[triage-prompts]] — `RUBRIC`, `FitAssessment`, `PROMPT_VERSION`
- [[triage-verdict]] — score and thresholds
- [[triage-graph]] · [[triage-evaluation]]
- [[Test suite#test_triage_graph.py]] · [[Test suite#test_triage_scoring.py]]

## Concepts
- [[Rules-first funnel]] · [[Structured output]] · [[LLM-as-judge]]
- [[Model roles]] · [[Prompt version]] · [[Send fan-out]]

## Related ADRs
- [[ADR-015-llm-cache]] — never pay twice for a verdict
- [[ADR-016-profile-minimisation]] — what the model reads about you
- [[ADR-017-home-country-gates]] — the configurable gates
- [[ADR-022-facts-and-sensitive-answers]] — same "facts, then code" stance for answers
- [[ADR-037-tracker-rules-batched-llm-code-match]] — same funnel for mail

## Related
- [[Decisions MOC]]
- [[Ch05-llm-nodes]]
- [[Ch06-models-judges-cost]]
- [[Triage (graph)]]
- [[CLI reference#jobhunt show]]
