---
type: graph
tags: [jobhunt/graph, jobhunt/tracker]
source: src/jobhunt/tracker/graph.py, src/jobhunt/tracker/nodes.py, src/jobhunt/tracker/state.py
milestone: M8
aliases: [tracker graph, mail tracker]
---

# Tracker (graph)

> **Read recent Gmail (read-only), drop obvious noise with rules, classify the rest in small LLM batches, and let code match each mail to an application and move its progress forward.**

## Purpose

Know which applications got a confirmation, an assessment, an interview, an offer or a rejection without reading every mail. The LLM only labels; matching to a job is code ([[ADR-037-tracker-rules-batched-llm-code-match]]).

## Diagram

```mermaid
flowchart LR
    S((START)) --> fetch_mail --> screen
    screen -- "Send × batches" --> classify --> match
    screen -. "nothing to classify" .-> match
    match --> finish --> E((END))
```

## State

[[tracker-state]]: `TrackerInput(days, limit, llm)`; internal `run_id`, `since_epoch`, `until_epoch`, `fetched`, `ignored`, `chunks`, `sorted: Annotated[list, operator.add]`, `matched`, `summary`. Mail bodies stay in SQLite, masked ([[ADR-038-mail-privacy]]).

## Nodes

| Node | What it does | Module |
|---|---|---|
| `fetch_mail` | Gmail API, `gmail.readonly`, since the last run (lookback 30 days, max 300) | [[core-gmail]], [[core-mail-store]] |
| `screen` | rules: ignore newsletters/alerts, split into batches of `batch_size` (6) | [[tracker-rules]] |
| `classify` | one LLM call per batch ([[Batched classification]]) | [[tracker-prompts]] |
| `classify_failed` | error handler: batch stays pending, `goto="match"` | [[tracker-nodes]] |
| `match` | code links each mail to an application; stages move forward only | [[tracker-nodes]] |
| `finish` | summary to `mail_runs` | [[tracker-nodes]] |

## Policies

`classify`: retry on timeout, `TimeoutPolicy` 300 s, `max_concurrency` 4. Custom stream steps `fetched`, `screened`, `sorted` feed progress bars.

## Interrupts and checkpointing

None. Wrong links are fixed by hand with `jobhunt mail link`.

## How it is run

`jobhunt track [--days N] [--limit N] [--no-llm]` (needs `[gmail] token_path`, [[CLI reference#jobhunt track]]); [[Daily run]] `step_track` (skipped without Gmail); [[Web console]] `/track/stream` over SSE.

## Data

[[table-mail]], [[table-mail_runs]], [[table-job_progress]], [[table-applications]].

## ADRs

[[ADR-037-tracker-rules-batched-llm-code-match]] · [[ADR-038-mail-privacy]] · [[ADR-042-gmail-login]]

## Chapters

[[Ch15-classification-streaming]]

## Tests

[[Test suite#test_tracker.py]]

## Related

- [[Graphs MOC]]
- [[pkg-tracker]]
- [[Job progress stages]]
- [[Runbook - tracking replies]]
- [[Runbook - Gmail login]]
- [[Custom stream]]
