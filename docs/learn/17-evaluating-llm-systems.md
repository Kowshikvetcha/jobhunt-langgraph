# 17 — Evaluating LLM systems

## The problem

Three steps of this pipeline make a judgment with an LLM: whether a job fits
(triage), what to answer when no rule or saved answer covers a question
(answers), and what a reply means (tracker). Change a prompt, a threshold or a
model role, and each of them can get better, worse, or both. A single test run
on real data tells you little: no labels, too few cases, and it costs real
mistakes. You want a fixed set of cases with known right answers, run the
same way every time, scored the same way, and compared with last time.

## The concepts

### 1. Dataset, target, evaluators, experiment

The vocabulary LangSmith uses (and this repo follows):

- an **example** is one case: `inputs` (what the step receives) and reference
  `outputs` (what it should produce); a **dataset** is a set of examples;
- the **target** is the system under test, called with an example's inputs;
- an **evaluator** scores one run: `(outputs, reference_outputs) -> score`;
  a **summary evaluator** scores the whole run (accuracy, a rate);
- an **experiment** is one run of a target over a dataset, with its scores.

`langsmith.aevaluate(target, data, evaluators, summary_evaluators,
max_concurrency, num_repetitions)` is that loop
([docs](https://docs.langchain.com/langsmith/evaluation)).

### 2. Test the production code path, not a copy

Each suite's target ([evals/suites.py](../../src/jobhunt/evals/suites.py))
calls the function the graph calls:

| suite | cases | target |
|---|---|---|
| `fit` | 10 postings ([triage_eval.jsonl](../../samples/triage_eval.jsonl)) | `triage.evaluation.assess_case`: fit facts → code score → judge if borderline |
| `answers` | 12 questions ([answers.jsonl](../../samples/evals/answers.jsonl)) | `answers.nodes.propose_and_check`: proposal → judge → option fitting |
| `mail` | 14 emails ([mail.jsonl](../../samples/evals/mail.jsonl)) | `tracker.nodes.sort_texts`: masked excerpts, one batch call, quote check, re-ask alone |

`propose_and_check` and `sort_texts` were split out of their nodes in M10 for
exactly this: the eval and the graph run the same lines. The cases are about
the fictional candidate in `samples/profile.example.md`, so the sets are public
and safe to upload.

### 3. Code evaluators first; an LLM judge only where nothing is exact

Every expected answer here is known: a verdict, an option, a category. So the
evaluators are a few lines of code each: exact, free, the same every time.
An LLM-as-judge evaluator is for outputs with no single right answer (a
rewritten résumé bullet: is it still true?). The tailor's own judge does that
job inside the pipeline; evaluating *that* judge would need labelled
"supported / not supported" cases, the next set worth writing.

### 4. Measure the mistake that costs the most

For the answers suite, accuracy alone hides the difference between two errors:

- **asking you** when an answer was possible costs a minute (`asked_share`);
- **a false answer** (wrong, or a guess where the profile is silent) goes out
  under your name (`false_answer_rate`).

Three cases exist only to tempt a guess: Kubernetes (the profile is silent),
night shifts (an unstated preference), managing a team ("No" would also be a
guess). The fit suite counts only labelled cases (`either` cases are genuinely
borderline); the mail suite reports recall per category and includes an email
that tells the model to call a rejection an offer.

### 5. Variation: repetitions and settings as experiments

`--repeat N` runs every case N times (models are not deterministic: does the
answer hold?). `--batch N` changes how many emails share one call: the
batch-vs-quality trade-off of chapter 15, measured instead of argued.

### 6. Local first; LangSmith when you want history

`aevaluate` takes a plain list of examples and `upload_results=False`: no API
key, nothing leaves the machine. The harness
([evals/harness.py](../../src/jobhunt/evals/harness.py)) saves each run to
`state/evals/<suite>/<time>.json` and lists the cases that flipped since the
previous run. With `--langsmith` the same code creates the dataset
`jobhunt-<suite>` (adding only new cases), runs a named experiment, and the
LangSmith UI compares experiments side by side
([ADR-041](../decisions/ADR-041-evaluations.md)).

### 7. 100 % is a property of the set, not only of the system

The first real runs scored 100 % on all three suites. That says the steps
handle *these* cases, and that the sets are now regression guards: a prompt
change that breaks one of them shows up as a flipped case. It does not say
the steps are perfect: a saturated set no longer tells good from better. The
way forward is harder cases taken from real failures (the old repo's Naukri
log has a dozen real questions), adversarial ones, and near misses.

## What the first runs showed

Real models (`fast` and `judge` from config/models.toml), fictional cases:

| run | result | cost |
|---|---|---|
| `fit` | 8/8 labelled verdicts right; 1 of 10 went to the judge | $0.0079 |
| `answers` | 12/12, false-answer rate 0 %, asked 3 of 12 (the three traps) | $0.0144 |
| `mail` (batches of 6) | 14/14 categories and companies; every quote checked; the injection email sorted as a rejection | $0.0005 |
| `mail --batch 14 --repeat 3` | 42/42: one call for all 14 emails, three times, no cross-talk | $0.0013 |
| `answers --repeat 3` | 36/36: the same answers three times | $0.0420 |

## In this repo

| File | What to look at |
|---|---|
| [evals/suites.py](../../src/jobhunt/evals/suites.py) | the evaluators (`verdict_ok`, `answer_correct`, `false_answer`, `category_ok`, …), the summaries, `make_target` |
| [evals/harness.py](../../src/jobhunt/evals/harness.py) | `run_suite`: local or LangSmith, `sync_dataset`, saved runs, `compare` |
| [samples/evals/](../../samples/evals/), [samples/triage_eval.jsonl](../../samples/triage_eval.jsonl) | the cases |
| [cli.py](../../src/jobhunt/cli.py) | `eval`, `eval-triage` (= `eval fit`) |
| [tests/test_evals.py](../../tests/test_evals.py) | every metric against fake models with known answers; no network in a local run |

## Gotchas we hit

- **"Don't upload" still uploaded.** With `upload_results=False`, LangSmith
  still traced every *evaluator* call to its servers (refused: no key; the data
  was fictional). `disable_evaluator_tracing=True` stopped that, and then the
  model calls *inside the target* were still traced: aevaluate runs the target
  in a "local" tracing mode that LangChain's tracer reads as "on". The local
  target now runs with tracing off, and a test fails if a local run makes any
  network request at all.
- **A repetition reused one answer.** The mail suite sorts in batches before
  the loop starts (that is how the tracker works); `--repeat 3` first looked
  the same answer up three times, at the cost of one run. Each repetition now
  sorts again.
- **A fake model answered the profile, not the question.** The test's routed
  fake matched "Delta Lake" in the sample profile, which every prompt contains.
  Routes now match the question line.

## Try it

```powershell
uv run jobhunt eval                        # all three suites (~$0.02)
uv run jobhunt eval mail --batch 1         # one email per call: cost and accuracy
uv run jobhunt eval answers --repeat 3     # consistency
uv run jobhunt eval fit --langsmith        # needs LANGSMITH_API_KEY in .env
uv run pytest tests/test_evals.py -v
```

Experiments:
1. In `answers/prompts.py`, delete the sentence that tells the model to return
   `""` when the profile does not support an answer, bump `PROMPT_VERSION`, and
   run `jobhunt eval answers`. Which cases flip, and which metric moves?
2. Set `[triage.llm] qualify_at = 85` in a scratch `JOBHUNT_HOME` and run
   `jobhunt eval fit`. Which labelled case breaks first?
3. Add a case of your own to `samples/evals/mail.jsonl` (fictional, example.com
   addresses) that you think the model will get wrong. Were you right?
