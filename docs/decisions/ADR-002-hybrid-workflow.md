# ADR-002: A hybrid workflow, not a multi-agent system

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0

## Context
The pipeline submits job applications under a real person's name. The previous
system was deliberately rules-only, with a "never guess" rule for legal and
factual questions, and its review concluded "an LLM can propose, never decide".
At the same time, the rebuild exists to learn agentic systems, and some steps
(judging fit, rewriting a resume, mapping an unfamiliar form) genuinely benefit
from LLM judgment.

## Options considered
1. **Port as-is** — rules only, LangGraph as orchestration. Safe; teaches little about LLMs or agents.
2. **Hybrid workflow** — a deterministic graph; LLM *nodes* for judgment calls;
   a judge model to verify generated content; one tool-calling agent for
   unfamiliar forms; `interrupt()` wherever the system would have to guess.
3. **Multi-agent supervisor** — a supervisor LLM routes between specialist
   agents. Teaches multi-agent patterns, but the control flow becomes
   non-deterministic, costs more, and is hard to audit. The LangGraph docs warn
   that "not every complex task requires this approach", and the
   `langgraph-supervisor` package is no longer actively maintained.

## Decision
Option 2. Deterministic gates and safety rules stay as code; LLMs score,
rewrite, classify and propose; a separate `judge` role verifies; a human
approves every submit; exactly one agent (M6c form agent), with no submit tool.

## Consequences
- Every irreversible action is reached through a fixed, testable path.
- LLM output never directly causes a submit: it is checked by code, a judge, or you.
- Multi-agent patterns are not exercised; the docs' "subagents" pattern can be
  added later if a real need appears.

## Links
- https://docs.langchain.com/oss/python/langgraph/workflows-agents
- https://docs.langchain.com/oss/python/langchain/multi-agent/index
