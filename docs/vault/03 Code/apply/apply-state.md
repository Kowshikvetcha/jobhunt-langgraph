---
type: module
tags: [jobhunt/module, jobhunt/apply, jobhunt/state]
source: src/jobhunt/apply/state.py
milestone: M3
aliases: [apply/state.py, jobhunt.apply.state, ApplicationState, Decision, HandoffAnswer]
---

# apply-state

> **The state of one application thread, plus the pydantic shapes your answers to its pauses must have.**

## Purpose

Everything in `ApplicationState` is saved by the checkpointer after every step and may wait for days, so it is plain JSON-friendly data. It carries `mode`: whether this attempt may ever submit is decided when the thread starts and is saved in state, **not** read from the run's context (which is not checkpointed and could differ on a later resume).

## Where it sits

Schema of the [[apply-graph]]; read and written by [[apply-nodes]] and [[apply-submit]]; the `answers` subgraph reads `job_id`, `job`, `channel`, `reading` and writes `answers` ([[answers-state]]); the `tailor` node maps `job_id`/`job` into [[tailor-state]] and `tailored` back. The resume values are built by [[apply-driver]].

## Interrupt answer models

| Model | Fields | Used by |
|---|---|---|
| `Decision` | `decision: Literal["approve","reject"]`, `note: str = ""`, `packet_hash: str = ""` (hash of the packet you looked at, ADR-020) | `review` and `approve` (`interrupt(..., response_schema=Decision)`) |
| `HandoffAnswer` | `done: Literal["applied","skipped"]`, `note: str = ""` | `handoff` (M6c) |

`SentAnswer` (`sent: "confirmed" | "not_sent"`, `note`) lives in [[apply-submit]]; `QuestionsReply` in [[answers-state]].

LangGraph validates the resume value against the `response_schema`: an invalid answer raises `pydantic.ValidationError`, nothing is saved, and the thread keeps waiting.

## `ApplicationInput` (input schema, `total=False`)

| Key | Type | Notes |
|---|---|---|
| `job_id` | `str` | the job |
| `mode` | `Literal["dry_run","live"]` | fixed for the thread's life |
| `application_id` | `int` | row in [[table-applications]]; absent in Studio runs |

## `ApplicationState` keys

| Key | Type | Reducer | Written by | Holds |
|---|---|---|---|---|
| `job_id` | `str` | last value | input | job id |
| `mode` | `"dry_run"` \| `"live"` | last value | input | may this thread ever submit |
| `application_id` | `int` (NotRequired) | last value | input | applications row id |
| `job` | `dict` | last value | `load_job` | title, company, location, url, source, ats, board_token, ats_job_id |
| `triage` | `dict` | last value | `load_job` | verdict, reason_code, reasons, fit_score, summary, top 5 unmet requirements (`gaps`), judge reason |
| `channel` | `str` | last value | `load_job`, `read_form` | `greenhouse`, a portal ATS, `naukri`, or `handoff` |
| `reading` | `dict` | last value | `read_form`, `submit` (Naukri `new_questions`) | the form as read from the page: status, url, final_url, reveal, frame, reason, source, agent report, allowed hosts, fields, questions |
| `review` | `dict` | last value | `review` | your `Decision` on a non-qualified job |
| `tailored` | `dict` | last value | `tailor` | the résumé result from [[tailor-nodes]] (`render`) |
| `answers` | `dict` | last value | `answers` / `answers_again` subgraph | status, source, from_page, counts, items |
| `form` | `dict` | last value | `fill_form` | fill report: status, fields (wanted / got / ok), problems, warnings, screenshot, read_by |
| `packet` | `dict` | last value | `prepare` | everything the approval shows |
| `packet_hash` | `str` | last value | `prepare` | sha256 of the packet, 16 hex chars |
| `approval` | `dict` | last value | `approve` | your `Decision` plus `at` |
| `outcome` | `dict \| None` | last value | `approve` (reset to `None`), `submit`, `record` | submit result, then final outcome |
| `sent` | `dict` | last value | `check_sent` | your answer to "did it go through?" (M6b) |
| `handoff` | `dict` | last value | `handoff` | applied or skipped by hand (M6c) |
| `events` | `list[str]` | **`operator.add`** | every node | audit trail: each node appends one timestamped line |

Only `events` has a reducer; every other key is overwritten by the latest write. `outcome` is set back to `None` by `approve` on every fresh decision, so a stale outcome from an earlier round (a refill that found the form changed) never survives.

## Design decisions

- [[ADR-020-approval-binding]] — approval bound to `packet_hash`; `mode` fixed in state; validated answers.
- [[ADR-018-thread-per-attempt]] — why the state must survive days of pauses.
- [[ADR-034-handoff-to-you]] — `HandoffAnswer`.

## Concepts used

[[State and reducers]] · [[Input and output schemas]] · [[Interrupts]] · [[Command resume]] · [[Approval packet hash]] · [[Dry run vs live]] · [[Permission in context]]

## Libraries

[[lib-pydantic]] · [[lib-langgraph]] · [[lib-python-stdlib]]

## Tests

[[Test suite#test_application.py]]

## Gotchas

- `# LEARN:` `mode` lives in state, never in the context: a live thread cannot be advanced to submit by a dry-run tool, nor a dry-run thread by a live one.
- `# LEARN:` passing `response_schema=Decision` means a malformed resume changes nothing; [[apply-driver]] deliberately does not record a `ValidationError` as the row's `last_error`.

## Related

[[pkg-apply]] · [[apply-graph]] · [[apply-nodes]] · [[apply-submit]] · [[apply-driver]] · [[answers-state]] · [[tailor-state]] · [[Ch08-interrupts]]
