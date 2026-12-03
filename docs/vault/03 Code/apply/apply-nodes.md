---
type: module
tags: [jobhunt/module, jobhunt/apply]
source: src/jobhunt/apply/nodes.py
milestone: M3
aliases: [apply/nodes.py, jobhunt.apply.nodes, load_job, read_form, fill_form, prepare, approve, handoff, record]
---

# apply-nodes

> **Every node and router of the application graph except `submit` / `check_sent`: load the job, read the form, call the tailor, fill and read back, build the packet, pause for you, record the outcome.**

## Purpose

The bodies behind [[apply-graph]]. Two rules keep a paused thread safe (chapter 08): an interrupt node only builds a payload and reads the answer (everything before `interrupt()` re-runs on every resume, so nothing there may have a side effect), and side effects (the browser in `read_form` / `fill_form`, writing the applications row in `record`) live in their own nodes and are safe to repeat.

## Where it sits

- Wired by [[apply-graph]]; state in [[apply-state]]; services from [[core-context]] (`get_services`).
- Calls: [[core-triage-store]] and [[core-jobs]] (`load_job`), [[apply-channels-portal]] / [[apply-form-agent]] / [[discover-sources-naukri]] (`read_form`), [[tailor-graph]] (`tailor`), [[apply-form]] + [[pkg-apply-channels]] (`fill_form`), [[core-browser]] (pages and `snapshot`), [[core-attempts]] and [[core-applications]] (`record`), [[answers-facts]] (`load_facts`).
- `submit` and `check_sent` are in [[apply-submit]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `SUPPORTED_CHANNELS` | const | `greenhouse`, `naukri` and every `portal.PORTAL_ATS`; anything else becomes `handoff` |
| `NAUKRI_NOTE` | const | text in the packet explaining what approving a Naukri job does |
| `packet_hash(packet)` | function | sha256 of the JSON-sorted packet, first 16 hex chars |
| `load_job` | node (async) | reads job + JD + triage row; builds `job`, `triage` (verdict, fit score, top 5 gaps), `channel` |
| `_job_ats` | helper | `source, ats, board_token, ats_job_id` from the jobs table |
| `route_after_load` | router | qualified → `["tailor","read_form"]` (static fan-out), else `"review"` |
| `review` | node, **interrupt** | payload `kind: "review"` with job + triage; returns your `Decision` |
| `route_after_review` | router | approve → `["tailor","read_form"]`, reject → `"record"` |
| `READING_KEYS` | const | reading keys kept in state |
| `read_form` | node (async) | which questions does the form ask? (see below) |
| `NAUKRI_HANDOFF` | const | reasons for `company_site` / `applied` / `unknown` Naukri pages |
| `_read_naukri` | helper | opens the Naukri job page in your Chrome (attach), screenshot, never clicks |
| `_read_with_agent` | helper | runs the [[apply-form-agent]] under the LLM budget, or hands off |
| `tailor` | node (async) | calls `tailor_graph.ainvoke({"job_id","job"})` and maps back `tailored` + an event |
| `_form_skip` | helper | a `form` dict with a status and reason (data, not an error) |
| `fill_form` | node (async) | fills the real form and reads it back; never submits |
| `_packet_answers` | helper | label, answer, source, status of each answer item (covered by the hash) |
| `prepare` | node (async) | builds `packet` (job, triage, channel, résumé, answers, form, mode) and `packet_hash` |
| `route_after_prepare` | router | abandoned answers or a closed posting → `record`; form `handoff` → `handoff`; else `approve` |
| `handoff` | node, **interrupt** | payload `kind: "handoff"` with the résumé; returns `HandoffAnswer` |
| `approve` | node, **interrupt** | payload `kind: "approve"`; loops until the answer's `packet_hash` matches (or reject); resets `outcome` |
| `route_after_approve` | router | approve → `submit`, else `record` |
| `_resolve_sent` | helper | your "did it go through?" into the attempt row (`attempts.resolve`), if still clicked/unconfirmed |
| `_record_handoff` | helper | "applied" → `attempts.record_manual` (a confirmed attempt); "skipped" → `skipped_by_you` |
| `record` | node (async) | final `outcome` + applications row `stage` / `outcome` / note; clears `waiting_*` |

## How it works

**`read_form`** (parallel with `tailor`, before `answers`):
1. `naukri` → `_read_naukri`: Naukri switched off → hand-off; no browser → `unavailable`; else open the page in your automation Chrome and classify it: `apply` (status `read`, keeping questions met in earlier tries of this thread), `closed`, or a hand-off reason; a login page / bot check raises (the run stops; `jobhunt continue` later).
2. Greenhouse or `handoff` channel → nothing to read (Greenhouse's API lists the questions).
3. Portal ATS: `portal.form_url`; a Workday-like host → hand-off; `allowed` = posting site + ATS domains; in one page `portal.read_form`; status `incomplete` → `_read_with_agent`. Any exception takes a [[Failure snapshot]] and re-raises. The stored reading drops page-local selectors (`public_fields`) and adds `questions_from(fields)`. `handoff` / `refused` set `channel = "handoff"`.

**`fill_form`** (after the join, before `prepare`), in order:
- answers abandoned → `skipped`; channel `handoff` → `handoff`; non-Greenhouse with no `read` reading → that status;
- Naukri → form `ready` with `NAUKRI_NOTE` (nothing to fill before Apply, ADR-036);
- no tailored PDF → `blocked`; Greenhouse without board/job id → `blocked`; no browser → `unavailable`;
- else `form_plan(answers, résumé)`, `channels.target(state, facts)`, `ch.fill_form(...)` with a screenshot into `state/artifacts/forms/<job>/<stamp>/`; an exception becomes status `error`; anything but `filled` gets a snapshot. `read_by` says who listed the questions (Greenhouse's API, the page, or the form agent).

**`record`** decides the final outcome: an `unconfirmed` submit with your `sent` answer → `submitted` / `not_sent` (confirmed by you); abandoned answers → `rejected_at_questions`; a hand-off → `applied_by_you` / `skipped_by_you`; a closed posting → `posting_closed`; no outcome → `rejected_at_review` / `rejected_at_approval`; otherwise the submit's own outcome. Stage is `rejected` for rejections and skips, `done` otherwise. Same UPDATE twice leaves the same row.

## Design decisions

- [[ADR-020-approval-binding]] — packet hash and the re-asking `approve` loop.
- [[ADR-029-greenhouse-dry-run-fill]] — `fill_form` as its own node, read-back in the packet.
- [[ADR-032-portal-forms-read-from-the-page]] / [[ADR-033-form-agent-constrained-reader]] — `read_form`.
- [[ADR-034-handoff-to-you]] — `handoff` and `_record_handoff`.
- [[ADR-026-subgraph-called-from-node]] — the `tailor` node's state mapping.
- [[ADR-036-naukri-apply-after-approval]] — `_read_naukri`, `NAUKRI_NOTE`.
- [[ADR-043-forms-in-your-chrome]] — forms in your attached Chrome.

## Concepts used

[[Interrupts]] · [[Command resume]] · [[Conditional edges]] · [[Super-step]] · [[Joins]] · [[State mapping]] · [[Subgraphs]] · [[Approval packet hash]] · [[Read-back]] · [[Hand-off]] · [[Failure snapshot]] · [[Errors as data]] · [[Fail closed]] · [[Launch vs attach]] · [[LLM budget]] · [[Application stages]]

## Libraries

[[lib-langgraph]] · [[lib-playwright]] · [[lib-chrome-cdp]] · [[lib-python-stdlib]]

## Config and data

[[config-settings]] (`[naukri] enabled`, `[form_agent]`, `[browser] snapshot_keep_days`) · [[data-facts]] · [[Artifacts folder]] · [[table-applications]] · [[table-attempts]] · [[table-triage]]

## Tests

[[Test suite#test_application.py]] · [[Test suite#test_application_form.py]] · [[Test suite#test_portal_flow.py]] · [[Test suite#test_naukri_flow.py]] · [[Test suite#test_form_agent.py]]

## Gotchas

- `# LEARN:` returning a **list** of node names from a router starts them in the same super-step (static fan-out; compare `Send`, which fans out over data).
- `# LEARN:` the first `interrupt()` call raises `GraphInterrupt`: the thread is saved and `ainvoke()` returns. On resume the node runs again from the top and the same call returns your validated answer.
- `# LEARN:` `response_schema` checks the shape; a rule needing state (is this approval for the packet on screen?) is checked in the node, and a bad answer leads to **another** `interrupt()` in the same node. Resume values are matched to interrupt calls by order, so earlier calls replay their earlier answers.
- `# LEARN:` `fill_form` is a side effect in the outside world, so it runs after the join and before `prepare`, never inside the approve pause. Filling without submitting is safe to repeat.
- `# LEARN:` recording "you applied" is a side effect: it happens in `record`, after the `handoff` pause, never inside it.
- `BrowserBusy` / `BrowserUnavailable` are deliberately not caught in `fill_form`: the run stops with the reason on the row.

## Related

[[pkg-apply]] · [[apply-graph]] · [[apply-state]] · [[apply-submit]] · [[apply-form]] · [[apply-form-agent]] · [[apply-channels-portal]] · [[tailor-graph]] · [[Application (graph)]] · [[Ch08-interrupts]]
