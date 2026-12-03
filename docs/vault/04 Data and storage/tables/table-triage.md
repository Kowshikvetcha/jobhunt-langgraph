---
type: table
tags: [jobhunt/table, jobhunt/triage]
source: src/jobhunt/core/db.py
milestone: M2
aliases: [triage table, verdicts]
---

# table-triage

> **One row per job: the latest triage decision and its evidence (rules, LLM fit, judge).**

Added by migration **3** (M2) in [[Schema migrations]]. Lives in the [[Domain database]]. Kept apart from
[[table-jobs]] so the job schema does not change when the triage rules do.

## Columns

| Column | Type | Meaning |
|---|---|---|
| `job_id` | TEXT PK, FK → jobs **ON DELETE CASCADE** | the job |
| `run_id` | TEXT NOT NULL | triage run that decided ([[table-triage_runs]]) |
| `rules_version` | TEXT NOT NULL | hash of the `[triage]` settings used — a changed setting re-triages |
| `stage` | TEXT, CHECK `rules` / `llm` / `judge` | which stage decided |
| `verdict` | TEXT, CHECK `qualified` / `needs_me` / `skipped` / `pending` | the decision |
| `reason_code` | TEXT NOT NULL | machine-readable reason (e.g. a gate name) |
| `reasons` | TEXT default `'[]'` | JSON list of evidence strings |
| `work_mode`, `work_evidence` | TEXT | remote / hybrid / on-site and the quote |
| `years_min`, `years_max`, `year_evidence` | INTEGER, INTEGER, TEXT | required experience and the quote |
| `stack_score` | REAL | keyword score 0..10 |
| `stack_terms` | TEXT | JSON `{term: weight}` that matched |
| `fit_score` | INTEGER | 0..100, **computed in code** from the LLM's assessment |
| `fit` | TEXT | JSON `FitAssessment` |
| `judge` | TEXT | JSON `JudgeVerdict` (borderline jobs only) |
| `models` | TEXT | JSON `{"fit": ..., "judge": ...}` model names |
| `updated_at` | TEXT NOT NULL | last write |

## Indexes

- `triage_verdict` on `(verdict, fit_score)` — "qualified, best fit first" for apply candidates.
- `triage_version` on `(rules_version)` — find rows decided under old settings.

## Who reads / writes

- **Writes:** `TriageStore.save()` (rules stage) and `update_llm()` (fit / judge) in [[core-triage-store]], from [[triage-nodes]].
- **Reads:** `candidates()` (what still needs triage), `get`, `listing`, `counts` ([[cli]] `triage`, `jobs`, `show`); [[core-applications]] joins it to pick apply candidates by fit; [[tailor-nodes]] and [[apply-nodes]] read the evidence.

## Why this shape

Rules first, LLM for facts, verdict in code ([[Rules-first funnel]], [[ADR-014-rules-first-llm-facts]]):
the LLM extracts facts and a fit assessment; thresholds `[triage.llm] qualify_at` / `skip_below` turn it into a verdict.

## Related

- [[Triage (graph)]]
- [[core-triage-store]]
- [[triage-verdict]]
- [[table-triage_runs]]
- [[LLM cache database]]
- [[Test suite#test_triage_graph.py]]
