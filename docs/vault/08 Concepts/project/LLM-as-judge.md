---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/llm]
source: src/jobhunt/triage/nodes.py, src/jobhunt/tailor/nodes.py, src/jobhunt/answers/nodes.py, src/jobhunt/playground/jd_summary.py
milestone: M0
aliases: [judge, second opinion, grader]
---
# LLM-as-judge

> **In one sentence:** a second model (role `judge`) checks another model's output against the source and returns a verdict, often with feedback, which code then acts on.

## Why it matters here
A model that writes or extracts can invent; a judge with the same rubric catches unsupported claims — but only where it pays, since it is the expensive call.

## How jobhunt uses it
- `judge` in [[triage-nodes]]: borderline fit scores only (45–69); `JudgeVerdict` recommends qualified / skipped / needs_me.
- `check` in [[tailor-nodes]]: `FactCheck` per draft item, only after code rules pass ([[Evaluator-optimizer]]).
- `propose_and_check` in [[answers-nodes]]: `AnswerCheck` must support the `fast` model's proposal, or the question goes to you.
- `judge` in [[playground-jd-summary]] (`Grounding`): the M0 toy.
- Evaluations use **code** evaluators instead, since every expected answer is known ([[LangSmith evaluations]]).

## The shape
```python
async with services.budget.atrack("judge"):
    judge = (await services.models.achat("judge")).with_structured_output(AnswerCheck)
    check = await judge.ainvoke(check_messages(profile, job, q, proposal.answer))
if not check.supported:
    return None, f"judge: {check.reason}", proposal.answer
```

## Gotchas
- Grade against the writer's contract: the first `jd_summary` judge rejected `"unknown"` the writer was told to use; write the rubric once and give it to both.
- The triage judge leans toward "apply" — acceptable because you approve every submit.
- A missing verdict must count as failing ([[Fail closed]]).

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch05-llm-nodes]] · [[Ch06-models-judges-cost]] · [[Ch11-workflow-patterns]]

## Related
[[Model roles]] · [[Evaluator-optimizer]] · [[Rules-first funnel]] · [[Structured output]] · [[Fail closed]]
