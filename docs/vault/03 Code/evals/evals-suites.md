---
type: module
tags: [jobhunt/module, jobhunt/evals]
source: src/jobhunt/evals/suites.py
milestone: M10
aliases: [evals/suites.py, jobhunt.evals.suites, SUITES, Suite]
---

# evals/suites.py

> **The three evaluation suites (fit, answers, mail): their fictional cases, code evaluators in LangSmith's signature, and targets that call the production code path.**

## Purpose

Defines what each LLM step is tested on and how it is scored. Every case is fictional (the candidate is `samples/profile.example.md`), so the sets are public and can be uploaded to LangSmith. Each target calls the **real** function the graph uses, never a copy, so a prompt or model change is measured exactly as it will run. Evaluators are code: every expected answer is known, so a comparison is exact and free, and no LLM grades an LLM.

## Where it sits

- **Used by:** [[evals-harness]] (`SUITES`, `Suite.split`, `make_target`), [[cli]] `jobhunt eval` (`show`, `got`, `want` to print rows).
- **Calls:** [[triage-evaluation]] (`sample_profile`, `assess_case`), [[answers-nodes]] (`propose_and_check`), [[answers-resolvers]] (`match_option`), [[tracker-nodes]] (`sort_texts`), [[tracker-prompts]] (`excerpt`), [[core-pii]] (`Masker`), [[core-attempts]] (`normalize_company`).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `verdict_ok` | evaluator | verdict equals the label; `either` accepts anything |
| `fit_summary` | summary | `accuracy` over labelled cases, `judged_share` |
| `answer_correct` | evaluator | same option, text containing the expected words, or no answer when none is expected |
| `false_answer` | evaluator | an answer given where it is wrong or unsupported |
| `answers_summary` | summary | `accuracy`, `false_answer_rate`, `asked_share` |
| `category_ok` / `company_ok` / `quote_checked` | evaluators | mail category, company (normalised), passed the quote check |
| `mail_summary` | summary | `accuracy` with per-category recall, `company_accuracy`, `unchecked_share` |
| `JOB` | const | fictional job used for answer proposals |
| `Suite` | frozen dataclass | name, file, description, evaluators, summary evaluators, model roles; `split`, `show`, `got`, `want` |
| `SUITES` | const | `fit`, `answers`, `mail` |
| `make_target(suite, services, cases, batch_size, repetitions)` | async function | the function `aevaluate` calls with each case's inputs |

### The suites

| Suite | Cases | Production path | Roles |
|---|---|---|---|
| `fit` | `samples/triage_eval.jsonl` | `assess_case`: fit facts, code verdict, judge | fast, judge |
| `answers` | `samples/evals/answers.jsonl` | `propose_and_check`, then `match_option` as the graph's finalize step does | fast, judge |
| `mail` | `samples/evals/mail.jsonl` | `sort_texts` in batches, quote check | fast |

## How it works

For `mail`, the target sorts **all** cases first, in batches of `batch_size` and once per repetition, exactly as the tracker does. Then it hands each case its next prediction. This way `batch_size` really changes what the model sees at once. Each batch gets its own `Masker([])`: the mail is fictional, so only addresses and numbers are masked.

## Design decisions

- [[ADR-041-evaluations]] — fictional public sets, code evaluators, production targets.
- [[ADR-037-tracker-rules-batched-llm-code-match]] — the mail suite measures the batched call.
- [[ADR-022-facts-and-sensitive-answers]] — a false answer costs more than asking you.

## Concepts used

[[LangSmith evaluations]] · [[False-answer rate]] · [[Saturated eval set]] · [[LLM-as-judge]] · [[Batched classification]] · [[Citations]] · [[Reversible masking]]

## Libraries

[[lib-langsmith]] (evaluator signature) · [[lib-python-stdlib]] (`dataclasses`, `collections.Counter`, `re`)

## Config and data

Cases and the fictional profile in the [[samples-folder]]; `[tracker] role`, `excerpt_chars`, `batch_size` in [[config-settings]].

## Tests

[[Test suite#test_evals.py]] (evaluators, summaries, suite splits, targets with fake models) · [[Live tests]] (`test_live_triage_eval.py` runs the fit set against real models).

## Gotchas

- `false_answer` is the metric that matters most for answers: asking you costs a minute, while a false answer goes out under your name.
- Mail predictions are popped from a list, so each repetition of a case gets its own answer rather than the same one reused.

## Related

- [[evals-harness]]
- [[pkg-evals]]
- [[triage-evaluation]]
- [[Ch17-evaluating-llm-systems]]
- [[Runbook - evaluations]]
- [[samples-folder]]
