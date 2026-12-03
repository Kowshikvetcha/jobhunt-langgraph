---
type: module
tags: [jobhunt/module, jobhunt/triage, jobhunt/llm]
source: src/jobhunt/triage/prompts.py
milestone: M2
aliases: [triage/prompts.py, jobhunt.triage.prompts, FitAssessment, JudgeVerdict, RUBRIC, trim_jd]
---
# triage-prompts

> What the triage LLMs are asked and the shapes they must answer in: one shared `RUBRIC`, the `FitAssessment` (writer) and `JudgeVerdict` (judge) schemas, JD trimming and hashing, and `PROMPT_VERSION`.

## Purpose
The model never outputs a verdict or a score. It **extracts facts** (requirements, whether the
profile meets each one, evidence, dealbreakers) and code turns them into a score and a verdict
([[triage-verdict]], [[ADR-014-rules-first-llm-facts]]). Facts are easier for a model to get right
and easier for you to audit than a number.

## Where it sits
- Used by [[triage-nodes]] (`assess_fit`, `judge`, cache keys), [[triage-evaluation]] (same prompts in the eval), [[evals-harness]] (records `PROMPT_VERSION`).
- `trim_jd` is reused by [[tailor-nodes]].

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `PROMPT_VERSION` | const `"fit-v4"` | part of the LLM cache key and the verdict stamp; bump on any prompt/schema change |
| `RUBRIC` | const str | the shared instructions for writer **and** judge |
| `Requirement` | pydantic model | one requirement (fields below) |
| `FitAssessment` | pydantic model | the writer's structured output |
| `JudgeVerdict` | pydantic model | the judge's structured output |
| `trim_jd(jd, max_chars)` | function | keep the opening (1,500 chars) + everything from the first requirements heading, within `max_chars` |
| `jd_hash(jd)` | function | sha256, 16 chars (goes into `FitTask`) |
| `fit_messages(profile, job, jd)` | function | `[SystemMessage(RUBRIC), HumanMessage(profile, job line, JD)]` |
| `judge_messages(profile, job, jd, assessment, score)` | function | system: review rules + `RUBRIC`; human: same as writer + the assessment JSON and computed score |

## Schemas
| Model | Field | Type | Meaning |
|---|---|---|---|
| `Requirement` | `text` | str | the requirement, shortened |
| | `importance` | `"must" \| "nice"` | unclear → must |
| | `met` | `"yes" \| "partial" \| "no"` | silence in the profile → no |
| | `evidence` | str | the profile fact, quoted briefly, or "" |
| `FitAssessment` | `summary` | str | one sentence: what the job is |
| | `requirements` | `list[Requirement]` | at most 12, most important first |
| | `dealbreakers` | `list[str]` | hard mismatches |
| | `rationale` | str | two sentences |
| `JudgeVerdict` | `corrections` | `list[str]` | specific errors in the assessment, or [] |
| | `recommended` | `"qualified" \| "skipped" \| "needs_me"` | final for borderline jobs |
| | `reason` | str | one or two sentences |

## The rubric's dealbreakers (closed list)
Security clearance · citizenship/residency/work authorisation · a required licence or certification · a required degree level · a required spoken language not shown (a profile written in a language shows it) · ≥ 3 more years than the profile shows. Anything else is never a dealbreaker.

## Version history
v1 "clearly cannot meet" (missed clearances) → v2 "silence on a mandatory credential = dealbreaker" → v3 closed list of six kinds (v2 over-applied to soft skills) → **v4** a profile written in a language shows that language.

## Design decisions
[[ADR-014-rules-first-llm-facts]] · [[ADR-015-llm-cache]] · [[ADR-016-profile-minimisation]]

## Concepts used
[[Structured output]] · [[LLM-as-judge]] · [[Prompt version]] · [[Citations]] · [[Model roles]]

## Libraries
[[lib-langchain]] (`SystemMessage`, `HumanMessage`) · [[lib-pydantic]]

## Tests
[[Test suite#test_triage_scoring.py]] (`trim_jd`) · [[Test suite#test_triage_graph.py]] · [[Test suite#test_evals.py]] · [[Test suite#test_live_triage_eval.py]]

## Gotchas
- `# LEARN:` writer and judge get the **same** rubric: a judge grading against a different contract than the writer rejects correct answers (lesson from M0).
- `# LEARN:` the profile comes first and is identical for every job, so provider prefix caching bills most input at the cached rate ([[Ch06-models-judges-cost]]).
- Give a model a closed list when you want a narrow rule; rerun the labelled set after every change ([[Ch05-llm-nodes]]).

## Related
[[triage-nodes]] · [[triage-verdict]] · [[triage-evaluation]] · [[pkg-triage]] · [[Ch05-llm-nodes]] · [[Prompt version]] · [[Where to change things]]
