---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/llm]
source: src/jobhunt/triage/nodes.py, src/jobhunt/answers/nodes.py, src/jobhunt/tailor/nodes.py, src/jobhunt/tracker/nodes.py
milestone: M0
aliases: [with_structured_output, pydantic schema output]
---
# Structured output

> **In one sentence:** `model.with_structured_output(Schema)` makes a chat model return a validated pydantic object instead of free text; the schema's field descriptions become part of the prompt.

## Why it matters here
jobhunt asks models for **facts it can check**, never for a verdict it must trust: code then scores, matches or reverts ([[ADR-014-rules-first-llm-facts]]).

## How jobhunt uses it
| Where | Schema(s) | Role |
|---|---|---|
| [[triage-nodes]] `assess_fit` / `judge`, [[triage-evaluation]] `assess_case` | `FitAssessment`, `JudgeVerdict` | fast / judge |
| [[answers-nodes]] `propose_and_check` | `Proposal`, `AnswerCheck` | fast / judge |
| [[tailor-nodes]] `rewrite` / `check` | `Draft` (with [[Citations]]), `FactCheck` | smart / judge |
| [[tracker-nodes]] `sort_texts` | `MailBatch` | fast |
| [[playground-jd-summary]] | `JDSummary`, `Grounding` | fast / judge |

## The shape
```python
async with services.budget.atrack("fast"):
    model = (await services.models.achat("fast")).with_structured_output(FitAssessment)
    assessment: FitAssessment = await model.ainvoke(messages)
score = fit_score(assessment)   # code decides (triage/verdict.py)
```

## Gotchas
- It is built on tool calling: test fakes need a `bind_tools` and a reply shaped like a tool call ([[Test fakes and fixtures]]).
- An unreadable reply (`OutputParserException`, `ValidationError`) must fail closed: the tailor treats it as "every item unchecked" ([[Fail closed]]).
- For an agent loop the equivalent is [[ToolStrategy]].

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch05-llm-nodes]] · [[ADR-014-rules-first-llm-facts]]

## Related
[[LLM-as-judge]] · [[Rules-first funnel]] · [[Citations]] · [[Model roles]] · [[lib-pydantic]] · [[lib-langchain]]
