---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/storage, jobhunt/tracker]
source: src/jobhunt/core/mail_store.py
milestone: M8
aliases: [core/mail_store.py, jobhunt.core.mail_store, MailStore]
---

# core/mail_store.py

> **`MailStore`: the tracker's record of the mail it has seen, its runs, and how far each job you applied to has got. Never stores message bodies.**

## Purpose

The plain-SQL side of the [[Tracker (graph)]]. It holds one row per Gmail message in [[table-mail]], one row per `jobhunt track` run in [[table-mail_runs]] (with the cursor where the next run starts), and one row per job in [[table-job_progress]] with the furthest stage its mail showed. Following [[ADR-038-mail-privacy]], only the sender, subject, Gmail's snippet and a short quote the classifier pointed at are stored, never a body.

## Where it sits

- **Built by:** [[core-services]], on its own domain-DB connection.
- **Used by:** [[tracker-nodes]] (through `asyncio.to_thread`), [[web-app]] (progress page, manual mail linking), [[cli]] (`mail`, `progress`).
- **Calls:** SQLite and `utc_now` from [[core-jobs]]. No LangGraph here.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `STAGES` | const | applied → confirmation → assessment → interview → offer → rejection |
| `RANK` | const | position of each stage; rejection ranks last, so it ends a job |
| `epoch_iso(epoch)` | function | Gmail epoch → ISO UTC |
| `.start_run` / `.finish_run` | methods | a [[table-mail_runs]] row with `since_epoch`, `until_epoch`, JSON summary |
| `.cursor()` | method | newest mail any **finished** run read: where the next run starts |
| `.last_run()` | method | the latest finished run |
| `.known(ids)` | method | which message ids are already stored (chunks of 500) |
| `.add(metas, run_id)` | method | `INSERT OR IGNORE` with status `new`; a seen message is left as it is |
| `.get` / `.with_status` / `.set_status` | methods | read and move messages between statuses |
| `.classified(id, category, company, role, evidence)` | method | the classifier's result and quote |
| `.to_match()` | method | classified, not tied to a job, not recruiter mail |
| `.matched` / `.unmatched` | methods | tie mail to a job (and application), or record why not |
| `.listing(...)` / `.counts()` | methods | for the console and CLI |
| `.candidates()` | method | latest application per job, with `sent` if an attempt is confirmed |
| `.job_exists(job_id)` | method | guards manual linking |
| `.advance(job_id, stage, stage_at, mail_id)` | method | moves forward only; safe to repeat |
| `.progress(limit)` | method | every job you applied to or have mail about, with its stage |

## How it works

```mermaid
stateDiagram-v2
    [*] --> new: add
    new --> ignored: rules say not job mail
    new --> pending: worth classifying
    pending --> classified: LLM category + quote
    pending --> unclassified: LLM failed or unchecked
    classified --> classified: matched to a job (job_id set)
```

`to_match` runs on every track, because an application started later may match mail that arrived earlier. `advance` upserts [[table-job_progress]] only when the new stage ranks higher, so replaying mail never moves a job backwards.

## Design decisions

- [[ADR-037-tracker-rules-batched-llm-code-match]] — rules, then a batched LLM, then a code match.
- [[ADR-038-mail-privacy]] — no bodies, only short evidence quotes.

## Concepts used

[[Job progress stages]] · [[Batched classification]] · [[Citations]] · [[Privacy model]]

## Libraries

[[lib-sqlite]] · [[lib-python-stdlib]] (`json`, `threading`, `datetime`)

## Config and data

[[table-mail]] · [[table-mail_runs]] · [[table-job_progress]] · reads [[table-applications]], [[table-attempts]], [[table-jobs]].

## Tests

[[Test suite#test_tracker.py]] (statuses, cursor, matching, forward-only progress).

## Gotchas

- The cursor counts only **finished** runs. A crashed run is read again next time, and `INSERT OR IGNORE` makes that harmless.
- `progress` shows a job as `applied` from its confirmed attempt even before any mail arrives.

## Related

- [[tracker-nodes]]
- [[Tracker (graph)]]
- [[core-gmail]]
- [[table-mail]]
- [[table-job_progress]]
- [[Runbook - tracking replies]]
- [[pkg-core]]
