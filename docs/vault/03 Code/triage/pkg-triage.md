---
type: package
tags: [jobhunt/package, jobhunt/triage]
source: src/jobhunt/triage/
milestone: M2
aliases: [triage, jobhunt.triage, triage/__init__.py, triage package]
---
# pkg-triage

> The triage package (M2): rule gates first, then an LLM fit assessment, then a judge for borderline scores; the verdict itself is computed in code.

## Purpose
Cuts ~19,400 discovered postings down to a few dozen worth applying to, cheaply and auditably. The
project's lesson in **LLM nodes**: structured output, facts not verdicts, caching, budgets and judges.
`__init__.py` holds only a docstring pointing at [[Ch05-llm-nodes]] and [[Ch06-models-judges-cost]].

## Files
| File | Note | Role |
|---|---|---|
| `__init__.py` | this note | docstring only |
| `graph.py` | [[triage-graph]] | wiring, policies, `CachePolicy` |
| `nodes.py` | [[triage-nodes]] | the funnel's nodes and routers |
| `state.py` | [[triage-state]] | state, fan-out payloads, `add_counts` |
| `rules.py` | [[triage-rules]] | deterministic gates |
| `prompts.py` | [[triage-prompts]] | rubric, schemas, `PROMPT_VERSION` |
| `verdict.py` | [[triage-verdict]] | score and thresholds |
| `profile.py` | [[triage-profile]] | masked profile + hash |
| `evaluation.py` | [[triage-evaluation]] | labelled sample-set runner |

## Layers
```mermaid
flowchart TD
    CLI["cli / runner / Studio"] --> G["triage-graph"] --> N["triage-nodes"]
    N --> R["triage-rules"]
    N --> P["triage-prompts"]
    N --> V["triage-verdict"]
    N --> PR["triage-profile"]
    E["triage-evaluation"] --> P
    E --> V
    N --> CORE["core: triage_store, budget, models, pii"]
```

## The funnel (one full real run)
19,383 jobs → title gate 1,455 → other gates 36 → LLM fit 36 → judge 22 → 22 qualified, 18 for you, ~$0.25 ([[Ch05-llm-nodes]]).

## Who uses it
[[cli]] (`triage`, `show`, `eval-triage`, `doctor`), [[runner]], Studio; outside: [[answers-resolvers]], [[answers-nodes]], [[answers-bank]] (rules), [[tailor-nodes]] (`trim_jd`), [[evals-suites]] / [[evals-harness]].

## Design decisions
[[ADR-014-rules-first-llm-facts]] · [[ADR-015-llm-cache]] · [[ADR-016-profile-minimisation]] · [[ADR-017-home-country-gates]] · [[ADR-003-model-roles]] · [[ADR-008-llm-budget]]

## Concepts used
[[Rules-first funnel]] · [[Structured output]] · [[CachePolicy]] · [[LLM-as-judge]] · [[Model roles]] · [[LLM budget]] · [[Prompt version]] · [[Home-country gates]] · [[Profile minimisation]]

## Libraries
[[lib-langgraph]] · [[lib-langchain]] · [[lib-pydantic]] · [[lib-langchain-openai]]

## Config and data
`[triage.gates]`, `[triage.llm]` ([[config-settings]], [[data-preferences]]); [[config-models]]; [[data-profile]]; tables [[table-triage]], [[table-triage_runs]]; [[LLM cache database]].

## Tests
[[Test suite#test_triage_graph.py]] · [[Test suite#test_triage_rules.py]] · [[Test suite#test_triage_scoring.py]] · [[Test suite#test_live_triage_eval.py]]

## Related
[[Triage (graph)]] · [[triage-graph]] · [[triage-nodes]] · [[Ch05-llm-nodes]] · [[Ch06-models-judges-cost]] · [[CLI reference#jobhunt triage]] · [[Code MOC]]
