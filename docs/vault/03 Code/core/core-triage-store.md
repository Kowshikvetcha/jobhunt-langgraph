---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/storage, jobhunt/triage]
source: src/jobhunt/core/triage_store.py
milestone: M2
aliases: [core/triage_store.py, jobhunt.core.triage_store, TriageStore]
---

# core/triage_store.py

> **`TriageStore`: which jobs need triage, their descriptions, and the verdict rows with their evidence. Shares `JobsRepo`'s connection and lock.**

## Purpose

The triage graph's record. It selects jobs to look at (never triaged, still pending, or decided under different settings), reads and fills in job descriptions, and saves one [[table-triage]] row per job: the verdict, the reason code and all the evidence behind it. It shares [[core-jobs]]'s single connection **and lock**, so job reads and verdict writes never interleave inside one transaction.

## Where it sits

- **Built by:** [[core-services]] (`TriageStore(jobs)`).
- **Used by:** [[triage-nodes]] (select, fetch missing JDs, save, update after the LLM), [[cli]] (`jobs --status`, `show`, `tailor`), [[apply-nodes]] (loading the job and its triage).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `JSON_COLUMNS` | const | `reasons`, `stack_terms`, `fit`, `judge`, `models`: encoded on write, decoded on `get` |
| `ROW_COLUMNS` | const | every column `save` writes |
| `TriageStore(jobs)` | class | takes the repo's `conn` and `lock` |
| `.start_run` / `.finish_run` | methods | [[table-triage_runs]] |
| `.candidates(rules_version, *, limit, job_ids, retriage)` | method | jobs with no row, `pending`, or a different `rules_version`; or the given ids; or all with `retriage` |
| `.jobs_with_text(ids)` | method | jobs with their JD (`COALESCE(jd, '')`), in chunks of 500 |
| `.ids_without_text(ids)` | method | which of these have no description yet |
| `.set_job_text(id, jd)` | method | store a fetched JD, only if longer than what is there |
| `.save(rows)` | method | upsert full verdict rows in one transaction (rules stage) |
| `.update_llm(rows)` | method | set the LLM-stage columns on rows the rules stage wrote; `COALESCE` keeps earlier evidence |
| `.get(job_id)` | method | one verdict joined with the job, JSON decoded (`jobhunt show`) |
| `.listing(verdict, limit)` | method | verdicts by fit score, then keyword score |
| `.counts()` | method | count per verdict + `untriaged` |

## How it works

The `rules_version` column holds a hash of the `[triage]` settings (and the prompt version). `candidates` compares it with today's stamp, so changing a gate or threshold makes the next triage re-check every job, while the LLM answers come back from the cache ([[ADR-015-llm-cache]]). The rules stage writes whole rows with `save`; the LLM and judge stages refine them with `update_llm`.

## Design decisions

- [[ADR-014-rules-first-llm-facts]] — rules first, LLM facts, code verdict; the row stores the evidence of each stage.
- [[ADR-011-postings-out-of-state]] — descriptions are read from the DB, not carried in state.
- [[ADR-015-llm-cache]] — a new stamp re-triages without paying again.

## Concepts used

[[Rules-first funnel]] · [[Prompt version]] · [[CachePolicy]] · [[LLM-as-judge]]

## Libraries

[[lib-sqlite]] · [[lib-python-stdlib]] (`json`, `threading`)

## Config and data

[[table-triage]] · [[table-triage_runs]] · [[table-job_texts]] · [[table-jobs]]; `[triage]` in [[config-settings]] determines the stamp.

## Tests

[[Test suite#test_triage_graph.py]] (verdict rows, re-triage, pending on budget) and [[Test suite#test_runner.py]] (seeded verdicts with the current stamp).

## Gotchas

- It must use the **same lock** as `JobsRepo`: two locks on one connection would let a transaction from one interleave with the other's statements.
- A test that seeds verdicts under a made-up `rules_version` gets them re-judged by the next triage ([[Ch16-serving-graphs]]).

## Related

- [[core-jobs]]
- [[triage-nodes]]
- [[Triage (graph)]]
- [[table-triage]]
- [[CLI reference#jobhunt show]]
- [[pkg-core]]
