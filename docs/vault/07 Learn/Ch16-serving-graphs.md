---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/serving]
source: docs/learn/16-serving-graphs.md
milestone: M9
aliases: ["Chapter 16", "16 — Serving graphs"]
---

# Ch16 — Serving graphs: a daily run, and a web console

> **Two new callers of existing graphs: a plain-Python daily runner (never submits) and a local FastAPI console that resumes threads in background tasks, queues decisions when another process holds the lease, streams SSE, and refuses anything a hostile page could send.**

## The problem
Something must run the pipeline every day and say what needs you; and you need a place to answer pauses in a browser. These are *serving* questions: how many processes may touch one thread, what the loser does, how a web request resumes a minutes-long run, what a page that can send an application must refuse.

## Concepts taught
- A runner that calls graphs, not a graph of graphs — application threads live for days and a pause would block a parent; each step has its own clock (`asyncio.wait_for`) and its failure is data; one code path for CLI, console and runner. The runner never submits (`allow_submit` is yours only).
- [[Leases]] + [[Resume requests queue]] — the console's decision is queued and applied by the runner's `requests` step; **a live approval is never queued** (it would end unsent or send unwatched).
- Resuming from a web request — read the row + `aget_state().interrupts`; the button calls the same driver function as a **background task**; the page refreshes while working; checkpointer opened per request.
- [[Stream modes]] over SSE — `/track/stream` writes one `data:` line per `astream` item.
- [[Agent Server and Studio]] — LangGraph's server vs this repo's own app: decisions must pass the driver's rules; the operations (thread ids, `aget_state`, `Command(resume=)`, streaming) are the same.
- A page that can send an application — 127.0.0.1 only + Host check (DNS rebinding), per-process form token + Origin check (CSRF), autoescape, files from `state/artifacts` only, two acts for a live submit, and a [[Content Security Policy]] with no inline code.
- Dashboard without a framework (ADR-044) — a view model between SQL and HTML; charts as server SVG (a ring with circumference 100); progressive enhancement; counted by job on Overview, by attempt on Applications; `POST /job/start` = `open_attempt` + background `run_attempt`.
- Scheduling on Windows — `schtasks ... /IT`, `jobhunt_daily.cmd`, a log per day, a toast.

## In this repo
- [[runner]] — `STEPS`, `_one`, `run_daily`, `chrome_ready`
- [[apply-driver]] — `apply_request`, `LiveNeedsYou`, `open_attempt`, `run_attempt`
- [[core-applications]] — `opened_today_by_channel`, `candidates(channel=)`, `stuck`, the request queue
- [[web-app]] — `local_only`, `checked_form`, `resume_later`, `/track/stream`
- [[web-view]] — `bucket`, `donut`, `log_width`, `overview`, `steps`
- [[web-templates]] · [[web-static]] · [[core-notify]]
- [[script-jobhunt-daily-cmd]] · [[script-notify]] · [[Run status files]]
- [[Test suite#test_runner.py]] · [[Test suite#test_console.py]] · [[Test suite#test_console_view.py]]
- Graph notes: [[Daily run]] · [[Web console]]

## Gotchas we hit
- **The run's triage re-judged the tests' jobs** — seed verdicts with the current rules version.
- **Opening an application graph opens the Store** — tests need the offline embeddings fake.
- **A queued live approval is a trap** — hence `LiveNeedsYou`, checked in the queue and the console.
- **`TestClient` runs background tasks before returning; a real browser didn't see "working"** — the redirect beat the task's lease; the console now marks the app working at the click and refreshes until the next pause (measured: POST 0.07 s, task start +0.05 s).
- **"Task was destroyed but it is pending!"** — the async Store's batch task; `open_store` now cancels and awaits it.

## Try it
- [[CLI reference#jobhunt run]] — `--step discover --step triage`, or the whole day
- [[CLI reference#jobhunt console]] — `--open`, `http://127.0.0.1:8765`
- [[CLI reference#jobhunt schedule]]
- Experiments (on a scratch `JOBHUNT_HOME` only): pass `allow_submit=True` from the runner; remove the token check and post from a foreign page; queue a live approval; add an inline script and watch the CSP block it.

## ADRs
- [[ADR-039-daily-runner]] · [[ADR-040-web-console]] · [[ADR-044-console-redesign]] · [[ADR-019-applications-table-leases]]

## Next chapter
→ [[Ch17-evaluating-llm-systems]]

## Related
- [[Learn MOC]]
- [[Runbook - daily run]]
- [[Runbook - console]]
- [[lib-fastapi]]
