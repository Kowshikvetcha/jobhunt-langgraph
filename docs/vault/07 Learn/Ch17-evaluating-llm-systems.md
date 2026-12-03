---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/evals]
source: docs/learn/17-evaluating-llm-systems.md
milestone: M10
aliases: ["Chapter 17", "17 — Evaluating LLM systems"]
---

# Ch17 — Evaluating LLM systems

> **Fixed sets of fictional labelled cases, run through the production functions with code evaluators, metrics chosen by the cost of the mistake, locally by default and as LangSmith experiments on request — and a 100 % score read as a property of the set.**

## The problem
Three steps judge with an LLM: fit (triage), answer proposals (answers), reply meaning (tracker). A prompt, threshold or model change can make each better, worse, or both. One run on real data has no labels and costs real mistakes. You want fixed cases, scored the same way, compared with last time.

## Concepts taught
- [[LangSmith evaluations]] — example (inputs + reference outputs), dataset, target, evaluator, summary evaluator, experiment; `aevaluate(...)` is the loop.
- Test the production code path — targets are the functions the graphs call:

| suite | cases | target |
|---|---|---|
| `fit` | 10 postings | `triage.evaluation.assess_case` |
| `answers` | 12 questions | `answers.nodes.propose_and_check` |
| `mail` | 14 emails | `tracker.nodes.sort_texts` |

- Code evaluators first — every expected answer is known; an [[LLM-as-judge]] evaluator is for outputs with no single right answer (the tailor's judge would need its own labelled cases).
- [[False-answer rate]] — asking you costs a minute, a false answer goes out under your name; three trap cases tempt a guess. Fit counts labelled cases only; mail reports recall per category and includes an injection email.
- Variation — `--repeat N` (consistency), `--batch N` (batch-vs-quality measured, not argued).
- Local first — `upload_results=False`, runs saved to `state/evals/<suite>/`, flipped cases listed; `--langsmith` creates `jobhunt-<suite>` datasets and named experiments.
- [[Saturated eval set]] — 100 % everywhere makes the sets regression guards; harder cases (real failures, adversarial, near misses) are next.

## First runs
| run | result | cost |
|---|---|---|
| fit | 8/8 labelled right; 1 of 10 to the judge | $0.0079 |
| answers | 12/12, false-answer rate 0 %, asked 3 (the traps) | $0.0144 |
| mail (batches of 6) | 14/14; injection email sorted as a rejection | $0.0005 |
| mail `--batch 14 --repeat 3` | 42/42, no cross-talk | $0.0013 |
| answers `--repeat 3` | 36/36 | $0.0420 |

## In this repo
- [[evals-suites]] — `verdict_ok`, `answer_correct`, `false_answer`, `category_ok`, summaries, `make_target`
- [[evals-harness]] — `run_suite`, `sync_dataset`, saved runs, `compare`
- [[triage-evaluation]] · [[answers-nodes]] · [[tracker-nodes]] — the targets
- [[samples-folder]] — `samples/evals/`, `samples/triage_eval.jsonl`
- [[Evaluation runs folder]]
- [[Test suite#test_evals.py]] — every metric with fake models; no network in a local run

## Gotchas we hit
- **"Don't upload" still uploaded** — evaluator calls were traced until `disable_evaluator_tracing=True`, then target model calls via a "local" tracing mode LangChain read as on; the target now runs with tracing off and a test fails on any network request.
- **A repetition reused one answer** — mail sorts in batches before the loop; each repetition now sorts again.
- **A fake answered the profile, not the question** — routes now match the question line.

## Try it
- [[CLI reference#jobhunt eval]] — all suites (~$0.02); `mail --batch 1`; `answers --repeat 3`; `fit --langsmith` (needs a key)
- [[CLI reference#jobhunt eval-triage]] (= `eval fit`)
- See [[Runbook - evaluations]].
- Experiments: delete the "return empty when unsupported" sentence and bump `PROMPT_VERSION`; `qualify_at = 85` in a scratch home; write a case you expect the model to miss.

## ADRs
- [[ADR-041-evaluations]] · [[ADR-014-rules-first-llm-facts]] · [[ADR-007-tracing]]

## Next chapter
This is the last chapter. Back to [[Learn MOC]], or revisit [[Ch00-roadmap]].

## Related
- [[Learn MOC]]
- [[lib-langsmith]]
- [[Glossary]]
- [[Decisions MOC]]
