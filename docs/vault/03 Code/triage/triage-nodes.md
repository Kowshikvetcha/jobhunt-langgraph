---
type: module
tags: [jobhunt/module, jobhunt/triage]
source: src/jobhunt/triage/nodes.py
milestone: M2
aliases: [triage/nodes.py, jobhunt.triage.nodes, select_jobs, apply_rules, assess_fit, review, judge, triage_version]
---
# triage-nodes

> Nodes and routing of the triage graph: title gate, JD fetch for list-only boards, the deterministic gates, an LLM fit assessment, a code verdict, a judge for the borderline band, and the summary.

## Purpose
Implements the funnel of [[Triage (graph)]]: free rules on everything, the LLM only on survivors,
code makes the call ([[ADR-014-rules-first-llm-facts]]). Job texts and full assessments never sit in
state for long: tasks carry ids and hashes, read texts from the database, and the barrier nodes
(`apply_rules`, `review`, `finish`) write verdicts as they go.

## Where it sits
- Wired by [[triage-graph]]; state in [[triage-state]].
- Calls [[triage-rules]] (`GateConfig`, `title_gate`, `gather_evidence`, `gate`), [[triage-prompts]] (schemas, messages, `trim_jd`, `jd_hash`, `PROMPT_VERSION`), [[triage-verdict]] (`fit_score`, `llm_outcome`), [[triage-profile]] (`load_fit_profile`), `JD_FETCHERS` from [[discover-sources-boards]].
- Services: `services.triage` ([[core-triage-store]]), `services.budget` ([[core-budget]]), `services.models` ([[core-models]]), HTTP ([[core-http]]) via [[core-context]].
- `triage_version` is also imported by `tests/test_runner.py` to compute the stamp a daily run expects.

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `new_run_id()` | function | `t<YYYYMMDDTHHMMSS>-xxxxxx` |
| `triage_version(settings_version, llm_on, profile_hash)` | function | verdict stamp: sha256 of `[triage]` settings hash + `PROMPT_VERSION` (or `rules-only`) + profile hash, 12 chars |
| `_row(...)` | helper | one `triage` row (`stage="rules"`, verdict, reason code, extras) |
| `select_jobs` | node | build `GateConfig`, load profile hash (fails early if missing), stamp, `triage.candidates(...)`, title gate, save skips, queue JD downloads |
| `route_jd` | router | `Send("fetch_jd", JDTask)` per queued JD, else `"apply_rules"` |
| `fetch_jd` / `fetch_jd_failed` | node / error handler | one list-only posting's text via `JD_FETCHERS`; `BoardNotFound` → empty; handler records `ok: False`, `goto="apply_rules"` |
| `_evaluate_batch` | helper (worker thread) | for each title-passed job: no JD → `needs_me/no_jd`; else evidence + `gate()` → skipped / needs_me / qualified (`rules_pass`, LLM off) / `pending/awaiting_llm` + a `FitTask` |
| `apply_rules` | node | runs `_evaluate_batch` in `asyncio.to_thread`; returns `fit_tasks` and counts |
| `route_fit` | router | `Send("assess_fit", FitTask)` per task, else `"finish"` |
| `fit_cache_key(task)` | cache key fn | sha256 of `PROMPT_VERSION` + every `FitTask` field (read with `.get`) |
| `_job_and_profile` | helper | the job with text + masked profile text |
| `assess_fit` | node (pure, cached) | `budget.atrack("fast")` → `achat("fast").with_structured_output(FitAssessment)` → `{"assessments": [{job_id, fit}]}` |
| `assess_failed` | error handler | `{job_id, error, budget: isinstance(BudgetExceeded)}`, `goto="review"` |
| `review` | node (barrier) | `fit_score` + `llm_outcome`; borderline + judge on → `JudgeTask`, verdict `pending/awaiting_judge`; borderline + judge off → `needs_me`; errors → `pending` with `budget_exhausted` / `llm_error`; `triage.update_llm` |
| `route_judge` | router | `Send("judge", JudgeTask)` per borderline job, else `"finish"` |
| `judge_cache_key(task)` | cache key fn | sha256 of fit key + assessment + judge model + `PROMPT_VERSION` |
| `judge` / `judge_failed` | node (pure, cached) / handler | role `judge`, `JudgeVerdict`; handler records error, `goto="finish"` |
| `finish` | node | judged verdicts (`judge_<recommended>`), totals, `spent_usd`, `triage.finish_run` |

## How it works
1. **Stamp first.** A verdict is current only if made with the same settings, prompt and profile. Changing any of them re-triages every job; the LLM cache answers what did not change.
2. **Pending is a real state.** Jobs that pass the rules are saved `pending/awaiting_llm` *before* the model sees them, so a crash or an exhausted budget leaves a visible, resumable state.
3. **Summary keys:** `considered`, `qualified`, `needs_me`, `skipped`, `pending`, `llm_candidates`, `assessed`, `judged`, `spent_usd`.

### Reason codes written here
`no_jd`, `rules_pass`, `awaiting_llm`, `llm_fit`, `llm_low_fit`, `llm_dealbreaker`, `llm_borderline`, `awaiting_judge`, `budget_exhausted`, `llm_error`, `judge_qualified`, `judge_skipped`, `judge_needs_me` (plus the gate codes from [[triage-rules]]).

## Design decisions
[[ADR-014-rules-first-llm-facts]] · [[ADR-015-llm-cache]] · [[ADR-016-profile-minimisation]] · [[ADR-012-fan-out-failures]] · [[ADR-003-model-roles]] · [[ADR-008-llm-budget]]

## Concepts used
[[Send fan-out]] · [[CachePolicy]] · [[Error handlers]] · [[Structured output]] · [[Model roles]] · [[LLM budget]] · [[LLM-as-judge]] · [[Rules-first funnel]] · [[Prompt version]] · [[Profile minimisation]] · [[Errors as data]]

## Libraries
[[lib-langgraph]] · [[lib-langchain]] · [[lib-pydantic]]

## Config and data
`[triage.gates]`, `[triage.llm]` ([[config-settings]], [[data-preferences]]); [[data-profile]]; tables [[table-triage]], [[table-triage_runs]], [[table-job_texts]], [[table-llm_usage]] (via the budget).

## Tests
[[Test suite#test_triage_graph.py]] · [[Test suite#test_runner.py]] · [[Test fakes and fixtures]]

## Gotchas
- `# LEARN:` `BudgetExceeded` is **raised** in `assess_fit`, not returned: a returned result would be cached and replayed tomorrow; an exception is never cached.
- `# LEARN:` `CachePolicy(key_func=...)` receives the node's input (the `Send` payload); everything that changes the answer is in the key, nothing else.
- `fit_cache_key` uses `task.get(...)` because `get_graph()` (diagrams, Studio) dry-runs it with placeholder input ([[Ch06-models-judges-cost]]).
- Parallel tasks call the model in no fixed order: test fakes must answer by content (`RoutedFakeChatModel`), not by queue ([[Ch05-llm-nodes]]).

## Related
[[triage-graph]] · [[triage-state]] · [[triage-rules]] · [[triage-prompts]] · [[triage-verdict]] · [[core-triage-store]] · [[Triage (graph)]] · [[Ch05-llm-nodes]]
