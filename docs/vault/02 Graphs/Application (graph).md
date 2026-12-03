---
type: graph
tags: [jobhunt/graph, jobhunt/apply]
source: src/jobhunt/apply/graph.py, src/jobhunt/apply/nodes.py, src/jobhunt/apply/state.py, src/jobhunt/apply/submit.py, src/jobhunt/apply/driver.py
milestone: M3–M7
aliases: [application graph, apply graph, application thread]
---

# Application (graph)

> **One checkpointed thread per application attempt: read the form, tailor the résumé and answer the questions in parallel, fill and read back the form, pause for your approval, and submit at most once — or hand the job to you.**

## Purpose

Everything that must stop and wait for a person lives here. The thread survives restarts (`AsyncSqliteSaver`), so you can approve from the CLI, the console or the next day's run. The submit is gated so a duplicate, a changed packet or a missing permission never clicks ([[Safety model]]).

## Diagram

```mermaid
flowchart TD
    S((START)) --> load_job
    load_job -- "qualified" --> tailor & read_form
    load_job -- "needs_me" --> review
    review -- "go" --> tailor & read_form
    review -- "reject" --> record
    read_form --> answers
    tailor --> fill_form
    answers --> fill_form
    fill_form --> prepare
    prepare -- "ready" --> approve
    prepare -- "unsupported / blocked" --> handoff --> record
    prepare -- "abandoned / closed" --> record
    approve -- "approved (live)" --> submit
    approve -- "rejected / dry run" --> record
    submit -- "unconfirmed" --> check_sent --> record
    submit -- "form changed" --> fill_form
    submit -- "new questions" --> answers_again --> fill_form
    submit -- "done" --> record --> E((END))
```

`tailor` and `answers` join into `fill_form` with `add_edge(["tailor","answers"], "fill_form")` ([[Joins]]). The generated diagrams are `docs/graphs/application.md` and `application_xray.md` (subgraphs expanded).

## State

[[apply-state]]: `job_id`, `mode` (`dry_run` | `live`), `application_id`, `job`, `triage`, `channel`, `reading`, `review`, `tailored`, `answers`, `form`, `packet`, `packet_hash`, `approval`, `outcome`, `sent`, `handoff`, and `events: Annotated[list, operator.add]` (the audit trail). Resume schemas: `Decision(decision, note, packet_hash)`, `HandoffAnswer(done: applied|skipped)`, `SentAnswer(sent: confirmed|not_sent)`.

## Nodes

| Node | What it does | Module |
|---|---|---|
| `load_job` | job + triage verdict from SQLite; picks the channel (greenhouse, naukri, portal ATS, else handoff) | [[apply-nodes]], [[core-jobs]] |
| `review` | `interrupt(kind="review")` for `needs_me` jobs | [[apply-nodes]] |
| `read_form` | reads the real form: Greenhouse API, portal page, Naukri drawer; the [[Form agent]] only if the page read is incomplete | [[apply-form]], [[apply-channels-greenhouse]], [[apply-channels-portal]], [[apply-channels-naukri]] |
| `tailor` | invokes the [[Tailor (subgraph)]] from inside the node | [[apply-nodes]], [[tailor-graph]] |
| `answers` | the compiled [[Answers (subgraph)]] added as a node | [[answers-graph]] |
| `answers_again` | a second copy of the subgraph for questions found at submit time (routing back to `answers` would wait forever on the join) | [[apply-graph]] |
| `fill_form` | fills the page in the browser and reads every field back | [[apply-form]], [[core-browser]] |
| `prepare` | builds the approval packet and its hash; decides approve / handoff / record | [[apply-nodes]] |
| `approve` | `interrupt(kind="approve")` loop until a decision carries the current `packet_hash` or rejects | [[apply-nodes]] |
| `submit` | the gated, at-most-once click ([[apply-submit]]) | [[apply-submit]], [[core-attempts]] |
| `check_sent` | `interrupt(kind="check_sent")` when the click could not be confirmed | [[apply-submit]] |
| `handoff` | `interrupt(kind="handoff")`: you apply by hand and say applied/skipped | [[apply-nodes]] |
| `record` | writes the outcome to the applications row | [[core-applications]] |

## Edges and routing

`route_after_load`, `route_after_review`, `route_after_prepare`, `route_after_approve`, `route_after_submit` (see diagram). Interrupt kinds: `review`, `questions` (from the answers subgraph), `approve`, `handoff`, `check_sent`.

## Submit gates (in order)

1. Approval's packet hash equals the current one ([[Approval packet hash]]).
2. `mode == "live"` in both state and context.
3. Prior attempt: a human-only state → unconfirmed; confirmed → submitted; started → not sent.
4. `allow_submit` in the runtime context ([[Permission in context]]); `[submit] enabled`.
5. Form filled (Naukri: ready); résumé hash unchanged; open blockers ≤ `max_open_blockers`; not already applied.
6. Gmail healthy when `require_gmail` (not for Naukri).
7. Expire stale attempts, then claim a write-ahead attempt ([[Write-ahead record]], [[Partial unique index]]); `mark_clicked` before the click.
8. After the click: confirmation page, a security code from Gmail ([[Security codes]]), or the receipt mail.

## Interrupts and checkpointing

- Thread id `job:<id>:<n>` — one per attempt ([[ADR-018-thread-per-attempt]]); metadata `graph_version="application-v7"`.
- `ainvoke(..., durability="sync")`; resumes with `Command(resume=...)` ([[Command resume]]).
- A lease on the applications row (15 min) stops two processes running one thread ([[Leases]]).
- `jobhunt history` and `--at` use [[Time travel]]; `prune-threads` removes old checkpoints.

## How it is run

`jobhunt apply`, `review`, `answer`, `approve`, `reject`, `continue`, `sent`, `done` ([[CLI reference#jobhunt apply]]); [[Daily run]] steps `continue`, `apply`, `requests`; [[Web console]] buttons. All go through [[apply-driver]].

## Data

[[table-applications]], [[table-attempts]], [[table-otp_codes]], [[Checkpoints database]], [[Store database]], [[Artifacts folder]].

## ADRs

[[ADR-018-thread-per-attempt]] · [[ADR-019-applications-table-leases]] · [[ADR-020-approval-binding]] · [[ADR-025-pdf-and-artifacts]] · [[ADR-028-browser-layer]] · [[ADR-029-greenhouse-dry-run-fill]] · [[ADR-030-live-submit-protocol]] · [[ADR-031-gmail-security-codes]] · [[ADR-032-portal-forms-read-from-the-page]] · [[ADR-034-handoff-to-you]] · [[ADR-036-naukri-apply-after-approval]] · [[ADR-043-forms-in-your-chrome]]

## Chapters

[[Ch07-checkpoints-threads]] · [[Ch08-interrupts]] · [[Ch10-subgraphs]] · [[Ch12-browser-nodes]] · [[Ch13-side-effects]] · [[Ch14-agents]]

## Tests

[[Test suite#test_application.py]] · [[Test suite#test_application_form.py]] · [[Test suite#test_submit_flow.py]] · [[Test suite#test_attempts.py]] · [[Test suite#test_portal_flow.py]] · [[Test suite#test_naukri_flow.py]] · [[Test suite#test_form_rules.py]] · [[Test suite#test_greenhouse_form.py]] · [[Test suite#test_portal_form.py]]

## Related

- [[Graphs MOC]]
- [[Answers (subgraph)]]
- [[Tailor (subgraph)]]
- [[Form agent]]
- [[pkg-apply]]
- [[Runbook - review and approve]]
- [[Runbook - live submit]]
- [[Attempt lifecycle]]
