---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/application]
source: docs/learn/08-interrupts.md
milestone: M3
aliases: ["Chapter 08", "08 — Interrupts"]
---

# Ch08 — Interrupts: pausing for a human and resuming from another process

> **`interrupt()` pauses a thread; `Command(resume=...)` continues it from any process; the paused node re-runs from its first line, so nothing before `interrupt()` may have a side effect. Answers are validated and approvals bound to a packet hash.**

## The problem
Every application waits for you at most twice — **review** (triage couldn't qualify it) and **approve** (the packet). The wait can last days and the answer comes from another process.

```mermaid
flowchart LR
    S((START)) --> load_job
    load_job -- qualified --> tailor & answers
    load_job -- else --> review{{review: pause}}
    review -- approve --> tailor & answers
    review -- reject --> record
    tailor --> prepare
    answers --> prepare
    prepare --> approve{{approve: pause}}
    approve --> submit --> record --> E((END))
```

## Concepts taught
- [[Interrupts]] — first call raises `GraphInterrupt`, the thread is saved, `ainvoke` returns `__interrupt__`; the payload is in `snapshot.interrupts[0].value`.
- [[Command resume]] — `ainvoke(Command(resume=value), config)`; the node re-runs and `interrupt()` returns the value.
- Rule: **no side effects before `interrupt()`** — effects go in later nodes (`record`, `submit`).
- Validation in two layers: shape via `response_schema=Decision` (invalid → `ValidationError`, nothing saved); state rules by calling `interrupt()` again with an error (resume values match calls *by order*).
- [[Approval packet hash]] — approval carries the hash shown; `submit` refuses a mismatch.
- [[Dry run vs live]] — `mode` lives in state; context is not checkpointed. See [[Permission in context]].
- [[Leases]] — resuming safely across processes; the applications row lists what waits.
- [[Joins]] — `route_after_load` returns `["tailor", "answers"]` (fan-out over nodes); `add_edge([...], "prepare")` waits for both.
- (M7) A question after approval: `submit → answers_again → fill_form → prepare → approve`, via a **second node holding the same subgraph** — routing back into `answers` would hang the join, which fires only when every source finished since it last fired.

## In this repo
- [[apply-nodes]] — `review`, `approve`, `record`
- [[apply-submit]] — the two gates, `route_after_submit`
- [[apply-state]] — `Decision`, `ApplicationState`
- [[apply-driver]] — `start`, `decide`, `waiting_payload`
- [[apply-graph]] — `answers_again`
- [[cli]] — `apply`, `pending`, `review`, `approve`, `reject`, `continue`
- [[Test suite#test_application.py]] · [[Test suite#test_naukri_flow.py]]

## Gotchas we hit
- **Code before `interrupt()` runs again — even on an invalid answer** (three runs for one decision in the spike).
- **A finished thread cannot be resumed** — the driver refuses (`Finished`); retries get a new thread.
- **Pending work must be listable without opening threads** — mirror the waiting state into SQL.
- **When the lease is held** (M9): the console queues the decision; a live approval is never queued; the CLI is told to retry.

## Try it
- [[CLI reference#jobhunt apply]] (`--top 3`) · [[CLI reference#jobhunt pending]] · [[CLI reference#jobhunt review]]
- [[CLI reference#jobhunt approve]] (`--note`) · [[CLI reference#jobhunt reject]] · [[CLI reference#jobhunt threads]] (`--all`)
- Experiments: two terminals approving the same thread (the `Finished` check, not the lease, stops it); remove `response_schema` and run `test_invalid_answer_changes_nothing`; route `submit` back into `answers` and watch the thread stall.

## ADRs
- [[ADR-019-applications-table-leases]] · [[ADR-020-approval-binding]] · [[ADR-036-naukri-apply-after-approval]]

## Next chapter
→ [[Ch09-store-memory]]

## Related
- [[Learn MOC]]
- [[Application (graph)]]
- [[Runbook - review and approve]]
- [[Spikes]]
