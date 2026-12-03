---
type: moc
tags: [jobhunt/moc, jobhunt/storage]
aliases: [Data MOC, Storage map]
---

# Storage MOC

> **Every database and file jobhunt keeps, who owns it, and which graph reads or writes it.**

jobhunt splits its data by *who owns it* and *how precious it is*:

| Folder | In git? | Holds | Notes |
|---|---|---|---|
| `config/` | yes | neutral defaults | [[config-settings]], [[config-models]] |
| `data/` | no (gitignored) | **your** inputs: facts, profile, résumé, boards, private values, Gmail files | [[data-folder]] |
| `state/` | no (gitignored) | everything the program writes: 5 SQLite files, artifacts, run status, eval runs, logs | this MOC |
| `samples/` | yes | fictional templates + eval sets | [[samples-folder]] |

## The map

```mermaid
flowchart LR
  subgraph state["state/ (gitignored)"]
    DDB[(jobhunt.db<br/>Domain database)]
    CK[(checkpoints.db)]
    ST[(store.db)]
    HC[(http_cache.db)]
    LC[(llm_cache.db)]
    ART[/artifacts/]
    RS[/run_status.json<br/>run_history.jsonl/]
    EV[/evals/]
  end
  subgraph data["data/ (gitignored)"]
    BJ[/boards.json/]
    PR[/profile.md/]
    FA[/facts.toml/]
    RES[/resume_source.md<br/>projects.json/]
    PV[/private_values.txt/]
    GM[/gmail_client.json<br/>gmail_token.json/]
  end
  D[Discover] -->|jobs, job_texts, boards,<br/>discover_runs, source_runs| DDB
  D --> HC
  BJ --> D
  T[Triage] -->|triage, triage_runs, job_texts| DDB
  T --> HC
  T <--> LC
  PR --> T
  A[Application] -->|applications, attempts,<br/>otp_codes, resume_requests| DDB
  A <--> CK
  A <--> ST
  A --> ART
  FA --> A
  RES --> A
  TR[Tracker] -->|mail, mail_runs, job_progress| DDB
  GM --> TR
  R[Daily run] --> RS
  E[jobhunt eval] --> EV
  ALL[every LLM node] -->|llm_usage| DDB
  PV -.masks.-> T
  PV -.masks.-> A
  PV -.masks.-> TR
```

## Databases

| Note | File | Owner library | Written by |
|---|---|---|---|
| [[Domain database]] | `state/jobhunt.db` | plain `sqlite3` + [[Schema migrations]] | every graph, via the store classes |
| [[Checkpoints database]] | `state/checkpoints.db` | [[lib-langgraph-checkpoint-sqlite]] (`AsyncSqliteSaver`) | [[Application (graph)]] threads |
| [[Store database]] | `state/store.db` | [[lib-langgraph-checkpoint-sqlite]] (`AsyncSqliteStore`) | [[Answers (subgraph)]] (answer bank) |
| [[HTTP cache database]] | `state/http_cache.db` | own code in [[core-http]] | discover and triage fetches |
| [[LLM cache database]] | `state/llm_cache.db` | [[lib-langgraph]] (`SqliteCache`) | [[Triage (graph)]] fit + judge nodes |

## Files

- [[Artifacts folder]] — tailored résumés, form screenshots, submit evidence, failure snapshots.
- [[Run status files]] — `run_status.json`, `run_history.jsonl`, lock files, daily logs.
- [[Evaluation runs folder]] — `state/evals/<suite>/<time>.json`.

## Tables of the domain database

| Table | Migration | Area |
|---|---|---|
| [[table-llm_usage]] | 1 (M0) | budget |
| [[table-jobs]] · [[table-job_texts]] · [[table-boards]] · [[table-discover_runs]] · [[table-source_runs]] | 2 (M1) | discover |
| [[table-triage]] · [[table-triage_runs]] | 3 (M2) | triage |
| [[table-applications]] | 4 (M3) | apply |
| [[table-attempts]] · [[table-otp_codes]] | 5 (M6b) | live submit |
| [[table-mail]] · [[table-mail_runs]] · [[table-job_progress]] | 6 (M8) | tracker |
| [[table-resume_requests]] | 7 (M9) | console |
| [[table-http_cache]] | (own file) | HTTP cache |

## Config and data notes

[[config-settings]] · [[config-models]] · [[config-langgraph-json]] · [[config-pyproject]] · [[env-file]] ·
[[data-folder]] · [[data-preferences]] · [[data-facts]] · [[data-profile]] · [[data-resume-source]] ·
[[data-projects]] · [[data-boards]] · [[data-private-values]] · [[data-gmail-credentials]] · [[samples-folder]]

## Why so many files?

- **Business record vs execution state** — deleting checkpoints must never lose history ([[ADR-009-sqlite]], [[Ch07-checkpoints-threads]]).
- **Disposable caches** live in their own files so they can be deleted freely ([[ADR-015-llm-cache]], [[ADR-010-http-client]]).
- **Personal data never in git** — `data/` and `state/` are gitignored ([[ADR-006-personal-data]], [[Privacy model]]).

## Related

- [[System architecture]]
- [[Domain database]]
- [[Schema migrations]]
- [[core-db]]
- [[core-settings]]
- [[Privacy model]]
- [[ADR-009-sqlite]]
- [[Home]]
