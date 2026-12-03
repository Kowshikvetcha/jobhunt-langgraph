---
type: graph
tags: [jobhunt/graph, jobhunt/runner]
source: src/jobhunt/runner.py
milestone: M9
aliases: [runner, daily runner, jobhunt run]
---

# Daily run

> **Plain Python, not a graph: runs discover, triage, continue, apply, requests and track one after another, each with a time limit, records problems, writes a status file and shows a toast. It never submits.**

## Purpose

One command the Windows scheduler can start every morning. It is deliberately not one big graph: per-job application threads must stay top-level so each can pause on its own ([[ADR-039-daily-runner]], [[Subgraphs]]).

## Flow

```mermaid
flowchart LR
    L[take state/runner.lock] --> D[discover] --> T[triage] --> C[continue] --> A[apply] --> R[requests] --> K[track]
    K --> W[write_status] --> N[toast] --> X[exit 0 / 1]
```

## Steps

| Step | What it does | Calls |
|---|---|---|
| `discover` | starts the automation Chrome first if Naukri is on; otherwise `include_sites=False` | [[Discover (graph)]] |
| `triage` | full triage with the LLM cache | [[Triage (graph)]] |
| `continue` | resumes threads left mid-way — with **no** submit permission | [[Application (graph)]] |
| `apply` | opens new attempts per channel: cap (`portal` 10, `naukri` 5) minus already opened today; `driver.start(..., runner.mode)` (default `dry_run`) | [[apply-driver]] |
| `requests` | works the console's queued requests; a live one that needs you finishes as "not applied" | [[Resume requests queue]] |
| `track` | the mail tracker; skipped without Gmail | [[Tracker (graph)]] |

- Each step runs via `_one` under `asyncio.wait_for(step_minutes)` (discover 45, triage 30, continue 30, apply 90, requests 30, track 15). A failure or timeout is a recorded problem; the next step still runs ([[Errors as data]]).
- `state/runner.lock` refuses a second run (`RunnerBusy`).
- Afterwards: `run_status.json`, `run_history.jsonl` (last 60), a toast; exit code 1 if anything went wrong ([[Run status files]]).

## Why it never submits

The runner's context never carries `allow_submit`; a live send needs your approval with the company typed ([[Permission in context]], [[Safety model]]).

## How it is run

`jobhunt run [--step NAME] [--no-toast]` ([[CLI reference#jobhunt run]]); `scripts/jobhunt_daily.cmd` from Task Scheduler ([[Runbook - scheduling]]); the console's Daily run page shows the status.

## ADRs, chapters, tests

[[ADR-039-daily-runner]] — [[Ch16-serving-graphs]] — [[Test suite#test_runner.py]]

## Related

- [[runner]]
- [[Runbook - daily run]]
- [[Web console]]
- [[script-jobhunt-daily-cmd]]
- [[script-notify]]
- [[Graphs MOC]]
