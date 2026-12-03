---
type: adr
tags: [jobhunt/adr, jobhunt/foundations]
source: docs/decisions/ADR-002-hybrid-workflow.md
milestone: M0
aliases: [ADR-002, "ADR 002", Hybrid workflow decision]
---

# ADR-002: A hybrid workflow, not a multi-agent system

> **A deterministic graph with LLM *nodes*, a separate judge, a human approval before every submit, and exactly one agent (the M6c form agent, with no submit tool).**

## Status
Accepted · **M0** · 2026-11-29

## Context
- The pipeline submits job applications under a real person's name.
- The previous system was rules-only with a "never guess" rule; its review concluded *"an LLM can propose, never decide"*.
- The rebuild exists to learn agentic systems, and some steps (judging fit, rewriting a résumé, mapping an unfamiliar form) really do benefit from LLM judgment.

## Decision
- **Option 2, hybrid workflow.** Deterministic gates and safety rules stay as code.
- LLMs score, rewrite, classify and propose; a separate `judge` role verifies.
- A human approves every submit (`interrupt()` wherever the system would otherwise guess).
- Exactly one agent: the M6c form agent, and it has no submit tool.

## Alternatives considered
| Option | Verdict |
|---|---|
| Port as-is (rules only, LangGraph as orchestration) | safe, but teaches little about LLMs or agents |
| **Hybrid workflow** (chosen) | fixed paths for everything irreversible, LLM judgment where it pays |
| Multi-agent supervisor | non-deterministic control flow, more cost, hard to audit; the docs warn not every task needs it and `langgraph-supervisor` is no longer actively maintained |

## Consequences / trade-offs
- Every irreversible action is reached through a fixed, testable path.
- LLM output never directly causes a submit: it is checked by code, a judge, or you.
- Multi-agent patterns are not exercised; the docs' "subagents" pattern could be added later if a real need appears.

## Where in the code
- [[triage-verdict]] — the LLM extracts facts, code decides
- [[tailor-checks]] — code rules before the judge
- [[answers-nodes]] — `propose_and_check`: a proposal the judge must confirm
- [[apply-form-agent]] — the only agent, read-only tools
- [[apply-submit]] — the fixed, gated submit path

## Concepts
- [[Workflow vs agent]] — the line this ADR draws
- [[LLM-as-judge]] · [[Model roles]] — the `judge` role verifies
- [[Interrupts]] — where a human replaces a guess
- [[create_agent]] — the single agent

## Related ADRs
- [[ADR-014-rules-first-llm-facts]] — the same idea in triage
- [[ADR-024-tailor-evaluator-optimizer]] — the same idea in tailoring
- [[ADR-033-form-agent-constrained-reader]] — why the one agent only reads
- [[ADR-030-live-submit-protocol]] — the human gate before a submit

## Related
- [[Decisions MOC]]
- [[Ch00-roadmap]]
- [[Ch11-workflow-patterns]]
- [[Ch14-agents]]
- [[Safety model]]
