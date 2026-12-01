# ADR-041: Evaluations: fictional labelled suites, production targets, code evaluators, LangSmith's harness local-first

- **Status:** accepted
- **Date:** 2026-12-01
- **Milestone:** M10

## Context
Three steps judge with an LLM: triage fit, answer proposals, mail sorting.
M2 had a ten-case labelled set for triage (`jobhunt eval-triage`), and the
plan's M10 asked for LangSmith datasets and evaluators for fit, answer
proposals and email classification. The project has no LangSmith API key
configured, and personal data must never reach a dataset.

## Options considered
1. **LangSmith only**: datasets and experiments in the cloud. Needs a key for
   every run, and every run is an upload.
2. **A home-made harness**: loops and scores in plain Python. No lock-in, but
   re-builds what LangSmith's evaluator API already defines.
3. **LangSmith's `aevaluate`, local by default**: the same targets and
   evaluators run with a list of examples and `upload_results=False`; with
   `--langsmith`, a dataset and an experiment in LangSmith.

## Decision
Option 3 (`jobhunt/evals`, `jobhunt eval [fit|answers|mail] [--langsmith]
[--batch N] [--repeat N]`):
- **Cases are fictional** (the candidate of samples/profile.example.md;
  example.com addresses), in `samples/`; safe to publish and to upload.
- **Targets call the production code path** (`assess_case`,
  `propose_and_check`, `sort_texts`, split out of their nodes for this).
- **Code evaluators**, since every expected answer is known; summary metrics
  chosen by the cost of the mistake (the false-answer rate apart from
  accuracy; recall per mail category; labelled-only accuracy for fit).
- **Local runs reach no network**: `upload_results=False`,
  `disable_evaluator_tracing=True`, and the target run with tracing off (both
  were found uploading in testing); a test fails on any request.
- **Every run saved** in `state/evals/<suite>/` with prompt versions, models,
  batch size and cost, and compared with the previous run (flipped cases).
- `--langsmith` (needs `LANGSMITH_API_KEY`): `jobhunt-<suite>` datasets
  created once, new cases added by id; experiments with the run's metadata;
  the client carries the anonymizer (ADR-007).

## Consequences
- A prompt or model change is measured in about a minute for ~$0.02.
- The first run scored 100 % everywhere: the sets are regression guards now,
  and need harder cases (real failures, adversarial ones) to compare models.
- Not covered yet: the tailor's writer and judge, the form agent (each needs
  its own labelled cases).

## Links
- https://docs.langchain.com/langsmith/evaluation
- `src/jobhunt/evals/`, `samples/evals/`, `samples/triage_eval.jsonl`, `tests/test_evals.py`
- `docs/learn/17-evaluating-llm-systems.md`; ADR-007 (tracing), ADR-014 (rules first, LLM facts)
