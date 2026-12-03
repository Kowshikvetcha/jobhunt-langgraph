---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/evaluation]
source: src/jobhunt/evals/harness.py, samples/triage_eval.jsonl, samples/evals/
milestone: M10
aliases: [saturation, 100 percent, regression guard]
---
# Saturated eval set

> **In one sentence:** an eval set every candidate scores 100 % on: still a regression guard, no longer able to tell good from better.

## Why it matters here
The first real runs scored 100 % on all three suites (fit, answers, mail). That says the steps handle *these* cases — not that they are perfect.

## How jobhunt uses it
- The harness ([[evals-harness]]) saves every run and `compare` lists cases that flipped since the previous one: on a saturated set, any flip is a regression worth reading.
- Sets are small and fictional: 10 postings (`triage_eval.jsonl`), 12 questions, 14 emails ([[samples-folder]]).
- `--repeat N` checks consistency (models are not deterministic); `--batch N` measures the batching trade-off ([[Batched classification]]).

## The shape
```text
fit 8/8 labelled · answers 12/12 · mail 14/14  ->  saturated
next: harder cases from real failures, adversarial ones, near misses
```

## Gotchas
- 100 % is a property of the set as much as of the system.
- Real-failure cases must be rewritten as fictional ones before they join the public sets.

## Learn more
[[Ch17-evaluating-llm-systems]] · [[ADR-041-evaluations]] · [[Runbook - evaluations]]

## Related
[[LangSmith evaluations]] · [[False-answer rate]] · [[Evaluation runs folder]] · [[samples-folder]]
