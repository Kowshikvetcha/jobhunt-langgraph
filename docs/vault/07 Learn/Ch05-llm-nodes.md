---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/triage]
source: docs/learn/05-llm-nodes.md
milestone: M2
aliases: ["Chapter 05", "05 — LLM nodes"]
---

# Ch05 — LLM nodes: rules first, structured facts, code decides

> **Triage runs free rules first, sends only survivors to the `fast` model, asks it for *facts* (requirements, evidence, dealbreakers) instead of a verdict, scores them in code, and calls the judge only on the borderline band.**

## The problem
~19,400 postings; you want the few dozen worth applying to. Rules alone are blind to meaning; an LLM on everything costs money daily and "the model said 73" can't be checked.

| Stage | Jobs left | Cost |
|---|---|---|
| all discovered | 19,383 | — |
| title gate | 1,455 | free |
| location, work mode, years, keyword score | 36 | free |
| LLM fit (`fast`) | 36 assessed | ~$0.03 |
| judge, borderline only | 22 judged | ~$0.22 |
| **result** | **22 qualified, 18 for you** | **~$0.25** |

## Concepts taught
- [[Rules-first funnel]] — cheapest filter first; `select_jobs` title gate, `apply_rules` batch in a worker thread.
- [[Structured output]] — `FitAssessment` with `Requirement(text, importance, met, evidence)`; facts, not a score.
- Code verdict — `fit = 100 × (0.8 must + 0.2 nice)`, capped at 25 with a dealbreaker; ≥ 70 qualified, < 45 skipped, between → judge.
- [[Send fan-out]] ×3 with barrier nodes (`apply_rules`, `review`, `finish`) that read reducers, write the DB and plan the next fan-out.
- [[State and reducers]] — a custom reducer `add_counts`.
- [[LLM-as-judge]] — only where it pays (the 45–69 band).
- "Pending" is a real state — written before the LLM sees a job, so budget, provider failure or crash lose nothing.

## In this repo
- [[triage-graph]] — wiring, `CachePolicy`, policies per node
- [[triage-nodes]] — `select_jobs`, `apply_rules`, `assess_fit`, `review`, `judge`, `finish`
- [[triage-prompts]] — shared `RUBRIC`, schemas, `PROMPT_VERSION` history
- [[triage-verdict]] — score and thresholds
- [[triage-rules]] — ported gates, configurable home country
- [[triage-state]] — `add_counts`
- [[triage-evaluation]] — `assess_case`, the labelled set runner
- [[Test suite#test_triage_graph.py]] · graph: [[Triage (graph)]]

## Gotchas we hit
- **Four prompt versions, each caught by the eval set (~$0.01 a run):** v1 too literal (a clearance job scored 50); v2 over-generalised dealbreakers (communication skills, mentoring); v3 a **closed list** of six kinds, but flagged English on English profiles; v4 "a profile written in a language shows that language". Lessons: closed lists for narrow rules, a labelled set, read real outputs.
- **Porting found two old bugs:** "not a remote role" counted as remote; "San Francisco, Remote" passed because remote locations were only checked against countries.
- **Prompt or profile changes must re-triage:** the verdict stamp became settings + `PROMPT_VERSION` + profile hash.
- **Fakes must answer by content:** parallel tasks call in no fixed order; `RoutedFakeChatModel` answers by job title.

## Try it
- [[CLI reference#jobhunt triage]] — new and pending only; `--no-llm` for rules only
- [[CLI reference#jobhunt jobs]] — `--status qualified`, `--status needs_me`
- [[CLI reference#jobhunt show]] — requirements, evidence, judge
- [[CLI reference#jobhunt eval-triage]] — the labelled set
- Experiments: `qualify_at = 60` (verdicts move, LLM from cache); delete the dealbreaker list and rerun the eval; `judge_borderline = false`.

## ADRs
- [[ADR-014-rules-first-llm-facts]] · [[ADR-016-profile-minimisation]] · [[ADR-017-home-country-gates]]

## Next chapter
→ [[Ch06-models-judges-cost]]

## Related
- [[Learn MOC]]
- [[Triage (graph)]]
- [[Prompt version]]
- [[table-triage]]
