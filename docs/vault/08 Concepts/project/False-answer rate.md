---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/evaluation]
source: src/jobhunt/evals/suites.py, samples/evals/answers.jsonl
milestone: M10
aliases: [false_answer, asked_share, costly error metric]
---
# False-answer rate

> **In one sentence:** the share of answered questions where the answer is wrong or unsupported — the costly error — measured apart from accuracy.

## Why it matters here
Two mistakes cost very different amounts: **asking you** when an answer was possible costs a minute (`asked_share`); a **false answer** goes out under your name. Accuracy alone blends them.

## How jobhunt uses it
- [[evals-suites]]: evaluator `false_answer(outputs, reference_outputs)` and the summary `answers_summary`, alongside `answer_correct`.
- Target: `answers.nodes.propose_and_check` — the same code the graph runs ([[answers-nodes]]).
- Three of the 12 fictional cases exist only to tempt a guess: a skill the profile is silent on, an unstated preference (night shifts), managing a team (where "No" would also be a guess).
- First real run: 12/12, false-answer rate 0 %, asked 3 of 12 — exactly the three traps.

## The shape
```text
answers suite: accuracy 12/12 · false_answer_rate 0 % · asked_share 3/12
```

## Gotchas
- A routed test fake once matched a word in the sample profile (in every prompt) instead of the question line.
- The other suites follow the same idea: fit counts only labelled (not `either`) cases; mail reports recall per category.

## Learn more
[[Ch17-evaluating-llm-systems]] · [[ADR-041-evaluations]] · [[Test suite#test_evals.py]]

## Related
[[LangSmith evaluations]] · [[Saturated eval set]] · [[Answer bank]] · [[LLM-as-judge]]
