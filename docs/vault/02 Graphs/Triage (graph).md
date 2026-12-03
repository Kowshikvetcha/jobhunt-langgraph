---
type: graph
tags: [jobhunt/graph, jobhunt/triage]
source: src/jobhunt/triage/graph.py, src/jobhunt/triage/nodes.py, src/jobhunt/triage/state.py
milestone: M2
aliases: [triage graph, triage]
---

# Triage (graph)

> **A funnel: free title and rule gates first, then a cheap LLM extracts fit facts (cached), code computes the verdict, and a judge model sees only the borderline band.**

## Purpose

Cut ~19,400 postings to a few dozen worth applying to, explainably and cheaply (~$0.25 a full run, $0 on re-runs from cache). The model never decides alone: it returns facts, code scores ([[ADR-014-rules-first-llm-facts]]).

## Diagram

```mermaid
flowchart LR
    S((START)) --> select_jobs
    select_jobs -- "Send × N (list-only boards)" --> fetch_jd --> apply_rules
    select_jobs -. "no JD to fetch" .-> apply_rules
    apply_rules -- "Send × M (passed the rules)" --> assess_fit --> review
    apply_rules -. "none passed" .-> finish
    review -- "Send × K (borderline)" --> judge --> finish
    review -. "none borderline" .-> finish
    finish --> E((END))
```

## State

[[triage-state]]: `TriageInput` (`limit`, `job_ids`, `retriage`, `llm`), `TriageOutput` (`run_id`, `summary`). Payloads `JDTask`, `FitTask` (every field that changes the answer — job id, title, company, location, `jd_hash`, `profile_hash`, model — because the cache key is computed from it), `JudgeTask`. Reducers: `jd_fetched`, `assessments`, `judgements` (`operator.add`) and `counts` with the custom `add_counts`. No JD text or full assessments travel in state.

## Nodes

| Node | What it does | Module |
|---|---|---|
| `select_jobs` | gate config, masked profile hash, verdict stamp `triage_version(settings, PROMPT_VERSION, profile)`; candidates (new, pending or decided under another stamp); title gate; queue JD downloads | [[triage-nodes]], [[triage-rules]], [[triage-profile]], [[core-triage-store]] |
| `fetch_jd` | one description for list-only ATS (SmartRecruiters, Breezy) | [[discover-sources-boards]] |
| `apply_rules` | `gather_evidence()` + `gate()` in a worker thread → skip / needs_me / pending (`awaiting_llm`) + `FitTask`s; with `llm=False` a pass is `qualified` | [[triage-rules]] |
| `assess_fit` | pure: `fast` model with `FitAssessment` structured output; `BudgetExceeded` raised (never cached) | [[triage-prompts]], [[core-budget]], [[core-models]] |
| `review` | code: `fit_score()`, `llm_outcome()` → qualified / skipped / borderline (`JudgeTask`) or needs_me if judging is off | [[triage-verdict]] |
| `judge` | pure: `judge` model with `JudgeVerdict`, same rubric | [[triage-prompts]] |
| `finish` | judged verdicts saved; summary incl. spend | [[triage-nodes]] |
| `*_failed` | error handlers: `fetch_jd_failed`, `assess_failed` (→ review, `pending` with `budget_exhausted`/`llm_error`), `judge_failed` (→ finish) | [[triage-nodes]] |

## Edges and routing

`route_jd`, `route_fit`, `route_judge` each return a list of `Send`s or the next barrier node. Thresholds from `[triage.llm]`: `qualify_at` 70, `skip_below` 45, `judge_borderline`.

## Policies

| Node | Cache | Retry | Timeout | Error handler |
|---|---|---|---|---|
| `fetch_jd` | — | HTTP retry (as discover) | 120 s | `fetch_jd_failed` |
| `assess_fit` | `CachePolicy(key_func=fit_cache_key, ttl=cache_days)` | `max_attempts=2`, only `NodeTimeoutError` (the SDK already retries 429/5xx) | 300 s | `assess_failed` |
| `judge` | `CachePolicy(judge_cache_key)` | same | 300 s | `judge_failed` |

The cache backend is given at compile time: `compile(cache=SqliteCache("state/llm_cache.db"))` by the CLI and runner; the Studio export has none. Caching works only because the LLM nodes are pure — writes happen in barrier nodes ([[ADR-015-llm-cache]]).

## Interrupts and checkpointing

None. Pending rows make a crash or exhausted budget visible and resumable: the next run re-asks, answered from cache where nothing changed.

## How it is run

- `jobhunt triage [--limit N] [--no-llm] [--retriage] [--job ID]` ([[CLI reference#jobhunt triage]]); `jobhunt show <id>` explains one verdict; `jobhunt eval fit` measures the LLM stage.
- [[Daily run]] `step_triage`; Studio graph `triage` (real LLM calls, no cache).

## Data

Reads [[table-jobs]], [[table-job_texts]]; writes [[table-triage]], [[table-triage_runs]], [[table-llm_usage]]; [[LLM cache database]]; [[data-profile]], [[data-preferences]].

## ADRs

[[ADR-014-rules-first-llm-facts]] · [[ADR-015-llm-cache]] · [[ADR-016-profile-minimisation]] · [[ADR-017-home-country-gates]] · [[ADR-003-model-roles]] · [[ADR-008-llm-budget]]

## Chapters and concepts

[[Ch05-llm-nodes]], [[Ch06-models-judges-cost]] — [[Rules-first funnel]], [[Structured output]], [[CachePolicy]], [[LLM-as-judge]], [[LLM budget]], [[Model roles]], [[Prompt version]], [[Home-country gates]], [[Profile minimisation]], [[Send fan-out]].

## Tests

[[Test suite#test_triage_graph.py]] · [[Test suite#test_triage_rules.py]] · [[Test suite#test_triage_scoring.py]] · [[Test suite#test_live_triage_eval.py]]

## Related

- [[Graphs MOC]]
- [[Discover (graph)]]
- [[Application (graph)]]
- [[pkg-triage]]
- [[triage-graph]]
- [[triage-evaluation]]
