---
type: module
tags: [jobhunt/module, jobhunt/interface, jobhunt/runner]
source: src/jobhunt/runner.py
milestone: M9
aliases: [runner.py, jobhunt.runner, run_daily, jobhunt run]
---

# runner.py

> **The daily run: plain async Python that calls the graphs in order (discover → triage → continue → apply → requests → track), each step under its own time limit, and writes what happened to `state/run_status.json`. It never submits.**

## Purpose

Runs the pipeline every morning without you ([[Daily run]]). It is **not a graph**: an application thread pauses for days, and an interrupt inside a subgraph would pause the whole parent, so the run would wait on your first approval ([[ADR-039-daily-runner]], [[ADR-018-thread-per-attempt]]). Each step invokes an existing graph or driver function exactly as the [[cli]] and the [[web-app|console]] do; a step that fails or runs out of time is recorded and the next one runs.

## Where it sits

- **Called by:** [[cli]] `run` (`asyncio.run(run_daily(...))`, wrapped in `traced(tags=["daily-run"])`), which `scripts/jobhunt_daily.cmd` runs from the Windows task ([[script-jobhunt-daily-cmd]]). The [[web-app]] and `doctor` only read its status (`read_status`).
- **Calls:** [[discover-graph]], [[triage-graph]], [[tracker-graph]] (`build().compile()` + `ainvoke`), the [[apply-driver]] (`open_graph`, `continue_`, `start`, `apply_request`), [[core-applications]] (caps, candidates, stuck, queue, waiting counts), [[core-browser]] (`FileLock`, `ensure_chrome`), [[core-http]], [[core-notify]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `HISTORY_KEEP` | const | 60 runs kept in `state/run_history.jsonl` |
| `RunnerBusy` | exception | another `jobhunt run` holds `state/runner.lock` |
| `StepReport` | dataclass | `name`, `status`, `seconds`, `detail`, `problems` of one step |
| `RunContext` | dataclass | `services`, `http`, `emit` (a print callback) and `naukri_ok` shared by the steps |
| `chrome_ready(settings)` | async function | `ensure_chrome(cdp_url, [runner] chrome_command, chrome_wait_seconds)`: is the automation Chrome up, start it if configured |
| `step_discover` | async step | Chrome check if `[naukri] enabled` (else `include_sites=False` + a problem); discover graph; a `site:` error is a problem, a failed board is only health data |
| `step_triage` | async step | triage graph compiled with `SqliteCache` (`limit=0, llm=True`) |
| `step_continue` | async step | `applications.stuck()` → `driver.continue_` each, **without** submit permission; `Busy` skipped |
| `step_apply` | async step | per channel (`portal`, `naukri`): `[caps]` − `opened_today_by_channel()` → `candidates(left, channel)` → `driver.start(..., [runner] mode)`; Naukri cap is 0 when Chrome did not answer |
| `step_requests` | async step | `open_requests()` → `driver.apply_request`; `Busy` → next time; `NotWaiting` / `Finished` / `LiveNeedsYou` → closed as "not applied"; result written with `finish_request` |
| `step_track` | async step | tracker graph if `services.gmail` exists, else status `skipped` |
| `STEPS` | dict | step name → step function (also the list of valid `--step` names) |
| `_one(name, ctx)` | async function | runs one step under `asyncio.wait_for(step_minutes)`; timeout → `timeout`, exception → `failed`, problems on an ok step → `problems` |
| `write_status(paths, status)` | function | atomic write of `run_status.json` (tmp + `replace`), append to `run_history.jsonl` keeping 60 |
| `read_status(paths)` | function | the last status, or `None` |
| `toast_text(status)` | function | `(title, body)` for problems, else for decisions waiting, else `None` |
| `run_daily(services, *, steps, emit, toast, http)` | async function | the run (below); returns the status dict |

## How it works

```mermaid
flowchart TB
    L["FileLock(state/runner.lock)<br/>busy → RunnerBusy"] --> V["validate step names"]
    V --> H["HttpClient for the whole run"]
    H --> S1["_one(discover)"] --> S2["_one(triage)"] --> S3["_one(continue)"] --> S4["_one(apply)"] --> S5["_one(requests)"] --> S6["_one(track)"]
    S6 --> W["waiting_counts() · finished · ok"]
    W --> WS["write_status → run_status.json + run_history.jsonl"]
    WS --> T["toast_text → notify.toast (if [runner] toast)"]
    T --> R["release lock (finally)"]
```

Each `_one` builds a fresh `StepReport`, so a step's failure becomes data (`status`, `problems`) instead of an exception that ends the run ([[Errors as data]]). The status dict holds `started`, `steps` (each report as a dict), `problems` (prefixed with the step name), `waiting` (by pause kind), `finished` and `ok`. The CLI turns `ok=False` into exit code 1, which the scheduled task shows as its "Last Result".

## Design decisions

- [[ADR-039-daily-runner]] — a Python runner, not a graph of graphs; steps, limits, status, toast, never submits.
- [[ADR-018-thread-per-attempt]] — each application is its own top-level thread the run starts and leaves paused.
- [[ADR-019-applications-table-leases]] — leases keep the run and the console off the same thread.
- [[ADR-040-web-console]] — decisions queued in the console while the run held a lease are applied by `step_requests`.
- [[ADR-030-live-submit-protocol]] — no step passes `allow_submit`; a live thread is prepared, never sent.
- [[ADR-043-forms-in-your-chrome]] — `ensure_chrome` moved from here into [[core-browser]] so every caller can start the automation Chrome.

## Concepts used

[[Workflow vs agent]] · [[Errors as data]] · [[TimeoutPolicy]] (and why it is not enough here) · [[Leases]] · [[Resume requests queue]] · [[Permission in context]] · [[Threads]] · [[Launch vs attach]] · [[Dry run vs live]]

## Libraries

[[lib-python-stdlib]] (`asyncio.wait_for`, `contextlib.AsyncExitStack`, `dataclasses`, `json`) · [[lib-langgraph]] (`SqliteCache`)

## Config and data

- `[runner]` (`steps`, `mode`, `step_minutes`, `toast`, `chrome_command`, `chrome_wait_seconds`), `[caps]` (`portal_per_day`, `naukri_per_day`), `[naukri] enabled`: see [[config-settings]] and [[data-preferences]].
- Writes [[Run status files]] (`state/run_status.json`, `state/run_history.jsonl`) and holds `state/runner.lock`.
- Reads and writes [[table-applications]] and [[table-resume_requests]] through [[core-applications]].

## Tests

[[Test suite#test_runner.py]]: every step in one run, the daily cap across runs, a failing step, a timeout, one run at a time, Naukri without Chrome, a stopped application continued, queued decisions applied and live approvals never, `toast_text`.

## Gotchas

- **A time limit per step, outside the graphs** (LEARN): a graph's `TimeoutPolicy` caps one node attempt, not a whole graph run; `asyncio.wait_for` caps the step.
- **The result is data** (LEARN, as in discover): `run_status.json` says every step's outcome and what waits for you; the toast says the same in two lines.
- `StepReport.status` documents `ok | skipped | failed | timeout`, but `_one` also sets **`problems`** when an ok step recorded problems.
- `status.json` is written to a `.tmp` file and renamed, so the console never reads half a file.
- The run's own triage step re-judges seeded verdicts if their rules stamp is stale (a test hit this, [[Ch16-serving-graphs]]).
- A live submit that stopped before its click is **not** continued with permission: it waits for your `jobhunt continue <#> --submit`.

## Related

- [[Daily run]]
- [[cli]]
- [[apply-driver]]
- [[core-applications]]
- [[web-app]]
- [[Runbook - daily run]]
- [[Runbook - scheduling]]
- [[Ch16-serving-graphs]]
