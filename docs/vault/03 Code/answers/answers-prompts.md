---
type: module
tags: [jobhunt/module, jobhunt/answers, jobhunt/llm]
source: src/jobhunt/answers/prompts.py
milestone: M4
aliases: [answers/prompts.py, jobhunt.answers.prompts, Proposal, AnswerCheck]
---

# answers-prompts

> **The two LLM steps for a screening question no rule or saved answer covers: a proposal from your masked profile, and a judge's check.**

## Purpose

Only for non-sensitive questions (never legal, salary or self-identification), only from your masked profile (`data/profile.md`), and a proposal is used only if the judge finds every claim in it stated in the profile. Anything else is asked.

## Where it sits

Used by `propose_and_check` in [[answers-nodes]] (role `fast` proposes, role `judge` checks). `PROMPT_VERSION` is recorded by [[evals-harness]]; [[evals-suites]] runs the answers eval against it.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `PROMPT_VERSION` | const | `"answer-v1"` |
| `RULES` | const | profile only; never invent experience, numbers, employers, dates, places or preferences; a choice copied verbatim; unsupported → `""` with low confidence; free text ≤ 3 sentences |
| `Proposal` | pydantic | `answer`, `confidence: "high" \| "low"`, `evidence` (profile facts quoted) |
| `AnswerCheck` | pydantic | `supported: bool` (every claim in the profile), `reason` |
| `_question_text(job, question)` | helper | job title/company, kind, label, options |
| `propose_messages(profile, job, question)` | function | system RULES + profile + question |
| `check_messages(profile, job, question, answer)` | function | judge system prompt ("a plausible but unstated claim is NOT supported") + proposed answer |

## Design decisions

[[ADR-022-facts-and-sensitive-answers]] · [[ADR-003-model-roles]] · [[ADR-016-profile-minimisation]] · [[ADR-041-evaluations]]

## Concepts used

[[Structured output]] · [[LLM-as-judge]] · [[Model roles]] · [[Profile minimisation]] · [[Prompt version]] · [[False-answer rate]]

## Libraries

[[lib-langchain]] · [[lib-pydantic]]

## Tests

[[Test suite#test_answers_flow.py]] · [[Test suite#test_evals.py]]

## Gotchas

- Low confidence or an empty answer never reaches the judge; a judge-rejected proposal is shown to you only as a suggestion.

## Related

[[pkg-answers]] · [[answers-nodes]] · [[evals-suites]] · [[Ch05-llm-nodes]] · [[Ch06-models-judges-cost]]
