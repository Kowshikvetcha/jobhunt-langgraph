# 05 — LLM nodes: rules first, structured facts, code decides

## The problem

Discover leaves ~19,400 postings in the database. You want the few dozen that
are worth applying to. Two ways to choose, each poor on its own:

- **Rules only** (the old system): fast, free and auditable, but blind to
  meaning. A JD that mentions "Spark" once in a list of 40 tools scores like a
  Spark role.
- **An LLM on everything**: understands meaning, but 19,400 calls cost money
  every day, and "the model said 73" can't be checked.

The triage graph combines them: **cheap rules first, the LLM only on what
survives, code makes the final call**.

```mermaid
flowchart LR
    S((START)) --> select_jobs
    select_jobs -- "Send x N" --> fetch_jd --> apply_rules
    select_jobs -.-> apply_rules
    apply_rules -- "Send x M" --> assess_fit --> review
    apply_rules -.-> finish
    review -- "Send x K (borderline)" --> judge --> finish
    review -.-> finish
    finish --> E((END))
```

A full real run over every discovered job (prompt v4, see the gotchas):

| Stage | Jobs left | Cost |
|---|---|---|
| all discovered jobs | 19,383 | — |
| title gate (regex on titles only) | 1,455 | free |
| location, work mode, years, keyword score | 36 | free |
| LLM fit (`fast`) | 36 assessed | ~$0.03 |
| judge (`judge`), borderline only | 22 judged | ~$0.22 |
| **result** | **22 qualified, 18 for you** | **~$0.25** |

Official docs: [Structured output](https://docs.langchain.com/oss/python/langchain/structured-output),
[Graph API — conditional edges, Send](https://docs.langchain.com/oss/python/langgraph/graph-api),
[Workflows — evaluator-optimizer](https://docs.langchain.com/oss/python/langgraph/workflows-agents).

## The concepts

### 1. Rules first: a funnel, cheapest filter first

`select_jobs` runs the title gate over every candidate (regexes on ~19,000
short strings, milliseconds). `apply_rules` runs the expensive checks
(work-mode classifier, years, keyword score, location and sponsorship) on the
~1,500 survivors, in one batch in a worker thread. Only jobs that pass
*every* rule become `Send("assess_fit", ...)` tasks.

The rules are ported from the old system ([triage/rules.py](../../src/jobhunt/triage/rules.py)),
with your tuning in `data/preferences.toml` ([ADR-017](../decisions/ADR-017-home-country-gates.md)).

### 2. Structured output: ask for facts, not a verdict

```python
class Requirement(BaseModel):
    text: str
    importance: Literal["must", "nice"]
    met: Literal["yes", "partial", "no"]
    evidence: str

class FitAssessment(BaseModel):
    summary: str
    requirements: list[Requirement]
    dealbreakers: list[str]
    rationale: str
```

The model never outputs a score or a verdict. It **extracts facts** — the
posting's requirements, whether your profile meets each one, and with what
evidence. Code ([triage/verdict.py](../../src/jobhunt/triage/verdict.py))
turns those into a number:

```
fit = 100 × (0.8 × must-have coverage + 0.2 × nice-to-have coverage)   yes=1, partial=0.5, no=0
      capped at 25 if there is any dealbreaker
≥ 70 qualified · < 45 skipped · in between: the judge decides
```

Why: a model is much better at "does this profile show Airflow?" than at
consistently mapping a whole posting to 73 vs 68. And when a verdict looks
wrong, `jobhunt show <id>` shows *which* requirement it misjudged
([ADR-014](../decisions/ADR-014-rules-first-llm-facts.md)).

### 3. Routing on data: three fan-outs in one graph

`route_jd`, `route_fit` and `route_judge` are conditional edges that each
return either a list of `Send`s or the name of the next node. Each fan-out is
followed by a barrier node (`apply_rules`, `review`, `finish`), which:

- reads the merged results from a reducer;
- writes the verdicts to the database;
- decides what the next fan-out gets.

Each step has one job, and each one is visible in Studio.

`counts` uses a **custom reducer**, `add_counts` in [triage/state.py](../../src/jobhunt/triage/state.py).
A reducer is any `(current, update) -> new` function. This one adds counts up
per key, so `select_jobs`, `apply_rules`, `review` and `finish` can each
report their own numbers.

### 4. A second model as judge, only where it pays

The judge (role `judge`) sees the same profile and posting, plus the
assessment. It checks the facts — is that requirement really in the posting?
does the profile really show it? — and recommends qualified, skipped or
needs_me. It runs **only for borderline scores** (45–69). That covered 22 of
36 jobs in a full run, and it was ~90% of the run's LLM cost (chapter 06).

### 5. "Pending" is a real state

A job that passed the rules is written as `pending / awaiting_llm` *before*
the LLM sees it, and stays pending if:

- the budget runs out;
- the provider fails;
- the run crashes.

The next run picks pending jobs up automatically. Nothing is lost and nothing
is silently skipped.

## In this repo

| File | What to look at |
|---|---|
| [triage/graph.py](../../src/jobhunt/triage/graph.py) | wiring, `CachePolicy`, retry/timeout/error handlers per node |
| [triage/nodes.py](../../src/jobhunt/triage/nodes.py) | the funnel; `assess_fit` and `judge` (pure LLM nodes); `review` (code verdict) |
| [triage/prompts.py](../../src/jobhunt/triage/prompts.py) | the shared `RUBRIC`, schemas, JD trimming, `PROMPT_VERSION` history |
| [triage/verdict.py](../../src/jobhunt/triage/verdict.py) | score and thresholds |
| [triage/rules.py](../../src/jobhunt/triage/rules.py) | ported gates, generalised to a configurable home country |
| [triage/evaluation.py](../../src/jobhunt/triage/evaluation.py) | the labelled sample set runner (`assess_case`, since M10 the target of `jobhunt eval fit`, [chapter 17](17-evaluating-llm-systems.md)) |
| [tests/test_triage_graph.py](../../tests/test_triage_graph.py) | funnel, judge, cache, budget, profile change |

## Gotchas we hit

- **The prompt took four versions, and the eval set caught every one.** Each
  run of `jobhunt eval-triage` costs ~$0.01:
  - **v1** said a dealbreaker is a requirement the candidate "clearly cannot
    meet". A posting requiring a TS/SCI clearance and US citizenship scored
    50, because the profile doesn't *say* the candidate lacks them. The model
    was being literal, not wrong.
  - **v2** said "silence on a mandatory credential means not met". The real
    run then flagged "exceptional communication skills" and "2 years
    mentoring" as dealbreakers: the model generalised the rule.
  - **v3** limits dealbreakers to an explicit list of six kinds. That left
    "English proficiency not shown" on three jobs whose profile is written in
    English.
  - **v4** adds "a profile written in a language shows that language".

  Lessons: give a model a *closed list* when you want a narrow rule; keep a
  labelled set to rerun after every change; and read real outputs, not just
  scores (`jobhunt show`).
- **Porting found two bugs in the old rules.** "This is not a remote role"
  was classified as *remote*: "remote role" matched a strong pattern before
  negations were checked. And "San Francisco, Remote" passed, because remote
  locations were only checked against country names, not cities. Both are
  fixed, with tests.
- **Prompt or profile changes must re-triage.** At first only *settings*
  changes re-checked decided jobs, so a better prompt never reached them. The
  stamp stored with each verdict is now settings + `PROMPT_VERSION` + profile
  hash.
- **Fakes must answer by content.** Parallel `Send` tasks call the model in
  no fixed order. A fake that replays a queue gives job A's answer to job B.
  `RoutedFakeChatModel` in [tests/fakes.py](../../tests/fakes.py) answers by
  the job title in the prompt.

## Try it

```powershell
uv run jobhunt triage                         # new and pending jobs only
uv run jobhunt triage --no-llm                # rules only, free
uv run jobhunt jobs --status qualified        # best fit first
uv run jobhunt jobs --status needs_me
uv run jobhunt show <job id>                  # requirements, evidence, judge
uv run jobhunt eval-triage                    # the labelled set, ~$0.01
uv run pytest tests/test_triage_graph.py -v
```

Experiments:
1. Set `qualify_at = 60` in `data/preferences.toml` (`[triage.llm]`) and run
   `jobhunt triage`. Every job is re-checked, the LLM answers come from the
   cache ($0), and only verdicts move.
2. Break the rubric on purpose (delete the dealbreaker list) and run
   `jobhunt eval-triage`. Which case fails first?
3. Set `judge_borderline = false`: borderline jobs become "for you" instead.
