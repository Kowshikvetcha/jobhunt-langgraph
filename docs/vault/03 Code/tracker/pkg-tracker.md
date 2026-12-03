---
type: package
tags: [jobhunt/package, jobhunt/tracker]
source: src/jobhunt/tracker/
milestone: M8
aliases: [tracker, jobhunt.tracker, tracker/__init__.py, tracker package]
---
# pkg-tracker

> The tracker package (M8): replies about your applications, read from Gmail, sorted by an LLM in checked batches, and tied to your applications by code.

## Purpose
After an application is sent, its outcome arrives by email. The tracker reads Gmail (read-only) since
its last run, ignores what is not about an application, classifies the rest, matches it to a job and
moves that job's stage forward. The project's lesson in **classifying many items and streaming a run**
([[Ch15-classification-streaming]]). `__init__.py` holds only a one-line docstring.

## Files
| File | Note | Role |
|---|---|---|
| `__init__.py` | this note | docstring only |
| `graph.py` | [[tracker-graph]] | wiring, LLM policies |
| `nodes.py` | [[tracker-nodes]] | fetch, screen, classify, match, finish |
| `state.py` | [[tracker-state]] | state and `ClassifyTask` |
| `rules.py` | [[tracker-rules]] | screen and match rules, `STAGE` |
| `prompts.py` | [[tracker-prompts]] | excerpts, `MailBatch`, `check` |

```mermaid
flowchart TD
    CLI["cli / runner / web console / Studio"] --> G["tracker-graph"] --> N["tracker-nodes"]
    N --> R["tracker-rules"]
    N --> P["tracker-prompts"]
    N --> CORE["core: gmail, mail_store, pii, budget, models"]
```

## Who uses it
[[cli]] (`track`, `mail list`, `mail link`, `progress`), [[runner]] (`step_track`, [[Daily run]]), [[web-app]] ([[Web console]]), [[evals-suites]] (mail suite).

## Design decisions
[[ADR-037-tracker-rules-batched-llm-code-match]] · [[ADR-038-mail-privacy]] · [[ADR-042-gmail-login]]

## Concepts used
[[Batched classification]] · [[Rules-first funnel]] · [[Citations]] · [[Reversible masking]] · [[Job progress stages]] · [[Stream modes]] · [[Prompt injection defence]]

## Libraries
[[lib-langgraph]] · [[lib-langchain]] · [[lib-pydantic]] · [[lib-google-api-python-client]]

## Config and data
`[tracker]`, `[gmail]` ([[config-settings]], [[data-preferences]], [[data-gmail-credentials]]); tables [[table-mail]], [[table-mail_runs]], [[table-job_progress]].

## Tests
[[Test suite#test_tracker.py]]

## Gotchas
- No email is sent or changed: the token needs only `gmail.readonly`.
- `[tracker] llm = false` keeps mail entirely on the machine; job mail waits as `pending`.

## Related
[[Tracker (graph)]] · [[tracker-graph]] · [[tracker-nodes]] · [[core-mail-store]] · [[Runbook - tracking replies]] · [[CLI reference#jobhunt track]] · [[Code MOC]]
