# 16 — Serving graphs: a daily run, and a web console

## The problem

Every graph runs from the CLI, one command at a time. A pipeline you live
with needs two more things:

- **something that runs it every day** without you: fetch, triage, start the
  best applications within the day's caps, read the mail, and tell you what
  needs you;
- **a place to decide**: the pauses (questions, approvals, hand-offs, "did it
  go through?") answered in a browser instead of a terminal.

Both are new *callers* of graphs that already exist. The questions are about
serving, not graph design: how many processes may touch one thread, what
happens when two do at once, how a web request resumes a thread that will
run for minutes, and what a web page that can send an application must refuse.

## The concepts

### 1. A runner that calls graphs, not one graph of graphs

`jobhunt run` ([runner.py](../../src/jobhunt/runner.py)) is plain async Python:
discover → triage → continue → apply → requests → track, each a function
that invokes a graph ([ADR-039](../decisions/ADR-039-daily-runner.md)).
Why not one big graph with these as nodes?

- **An application thread lives for days.** It pauses for you; an interrupt
  inside a subgraph pauses its parent (chapter 10). As one graph, the whole
  daily run would wait on your first approval. So each application is its own
  top-level thread (`job:<id>:<n>`), started by the runner and left paused.
- **Each step has its own clock and its own failure.** `TimeoutPolicy` caps
  one node *attempt*; the runner caps a whole step
  (`asyncio.wait_for(step, step_minutes)`), records a failure or a timeout as
  data, and runs the next step. The status (state/run_status.json) is the
  result: every step's outcome, the problems, and what waits for you.
- **The same graphs, the same way.** The CLI, the console and the runner
  call `driver.start`, `driver.decide`, the discover/triage/tracker graphs:
  nothing is special about being run at 09:30.

What the runner never does: submit. It may start threads in `live` mode, but
the permission to submit is a run's context (`allow_submit`), set only by an
action of yours (chapter 13).

### 2. Many processes, one thread: leases and a queue

Three processes can now reach one thread: the daily run, the console, the
CLI. The **lease** (chapter 08) lets only one advance it at a time. New in
M9 is what the loser does:

- the console's decision is **queued** (`resume_requests`), and the runner's
  `requests` step applies it with `driver.apply_request` once the lease is free;
- a **live approval is never queued**: applied later, from a queue, it would
  either end the thread without sending (no permission in that run) or send
  while you are not looking. You are told to try again in a minute.

### 3. Resuming a thread from a web request

The console ([web/app.py](../../src/jobhunt/web/app.py)) keeps nothing about a
thread in memory: a page reads the applications row (what waits) and
`graph.aget_state(config).interrupts` (what it waits *with*); a button calls
the same driver function the CLI does, which resumes with
`Command(resume=...)`. Because a resume may run for minutes (tailoring, a
browser filling a form), it runs as a **background task** (FastAPI's
`BackgroundTasks`) after the redirect, and the page shows "working" while the
lease is held (`<meta http-equiv="refresh">`). Errors land where the CLI
puts them: the row's `last_error`, or a message on the page.

The checkpointer is opened per request (`driver.open_graph`). SQLite
connections are cheap; a process-wide connection would need its own care
across the background tasks.

### 4. Streaming a run to the browser

The tracker can run from a button. `/track/stream` returns
**Server-Sent Events**: a response that stays open and writes one
`data: {...}` line per item of `graph.astream(..., stream_mode=["updates",
"custom"])`, which the page's `EventSource` appends to a log. Same stream as
the CLI's (chapter 15), different transport.

### 5. Your own server, or LangGraph's

LangGraph ships a server for graphs: `langgraph dev` (Studio, chapter 02) and
the deployed **Agent Server**, with HTTP endpoints for threads, runs,
interrupts, streaming, cron jobs and auth
([docs](https://docs.langchain.com/langgraph-platform)). This repo uses
`langgraph.json` for Studio, but serves its own small FastAPI app
([ADR-040](../decisions/ADR-040-web-console.md)):

- the domain record (applications, attempts, leases, queued decisions) lives
  beside the checkpoints, and decisions must go through the driver's rules
  (a live approval needs two acts; never queued);
- one user, one machine, SQLite, Windows: a local process is enough;
- the lessons here (thread ids, `aget_state`, `Command(resume=)`, streaming)
  carry over unchanged: the Agent Server's endpoints are the same operations.

For many users, the Agent Server (or the same driver behind an authenticated
API) and Postgres for checkpoints are the next step.

### 6. A web page that can send an application

A page on any website can make your browser send requests to 127.0.0.1. So
the console:

- listens on **127.0.0.1 only**, and refuses any other `Host` (DNS rebinding:
  `evil.example` resolving to 127.0.0.1);
- puts a **per-process token** in every form and refuses a post without it,
  or with another site's `Origin` (a foreign page cannot post a decision);
- **escapes everything** (Jinja2's autoescape): job titles and mail
  subjects come from the internet;
- serves **files from state/artifacts only** (no `..`);
- asks for a live submit the same two acts as the CLI: tick "send it" and
  type the company name;
- sends a **Content-Security-Policy** with every page (added with the
  redesign, ADR-044): `script-src 'self'; style-src 'self'` and no
  `'unsafe-inline'`, so even a title that slipped past escaping could not run
  script. That is why the pages have no `<script>` blocks, `style=""` or
  `onclick=`: the one script and one stylesheet come from `/static`.

### 6b. A dashboard without a front-end framework (ADR-044)

The console's look after the first live day: an Overview of what is applied
and what is not, a "not applied" list, a sidebar shell, a dark glass design.
It is still FastAPI + Jinja2, with three ideas worth knowing:

- **A view model between SQL and HTML.** `ApplicationStore.overview()` returns
  raw counts in one read; `web/view.py` turns them into what the page draws
  (which bucket an application is in, a ring's segments, log-scaled funnel
  bars). Templates only loop and print, and the arithmetic has unit tests on
  plain dicts (`tests/test_console_view.py`).
- **Charts as server-side SVG.** A ring whose circumference is 100
  (`r = 15.9155`) makes each segment's `stroke-dasharray` its percentage and
  its `stroke-dashoffset` where the one before ended. SVG *attributes* are
  not inline style, so the CSP allows them; no chart library is loaded.
- **Progressive enhancement.** Every form and link works with the script off.
  `console.js` only adds filters, search, relative times, the tracker's live
  log and a guard that keeps "Approve and send" disabled until both acts are
  done (the server checks them again).

Counting is **by job** on the Overview (its latest attempt: a job tried twice
counts once) and **by attempt** on the Applications page.

**Starting a thread from a button.** `POST /job/start` does in two parts what
`driver.start` does in one: `open_attempt` writes the applications row (so the
redirect can name the new `#id` straight away), and a background task calls
`run_attempt`, which runs the new thread until its first `interrupt()`. The
page shows "Working…" from the click until that pause, exactly like a resume.

### 7. Scheduling on Windows

`jobhunt schedule` prints one `schtasks /Create ... /IT` line: a daily task
that runs only while you are logged on (the automation Chrome and the
notification need your session). It runs `scripts/jobhunt_daily.cmd`: the
project's `.venv` (never a system Python), UTF-8, a log per day in
`state/logs`; the task's "Last Result" is 1 when a step had problems. A
Windows toast says what needs you (`core/notify.py`, `scripts/notify.ps1`).

## In this repo

| File | What to look at |
|---|---|
| [runner.py](../../src/jobhunt/runner.py) | `STEPS`, `_one` (time limit, errors as data), `run_daily` (lock, status, toast), `chrome_ready` |
| [apply/driver.py](../../src/jobhunt/apply/driver.py) | `apply_request`, `LiveNeedsYou` |
| [core/applications.py](../../src/jobhunt/core/applications.py) | per-channel caps (`opened_today_by_channel`, `candidates(channel=)`), `stuck`, the request queue |
| [web/app.py](../../src/jobhunt/web/app.py) | `local_only` (Host check + CSP), `checked_form`, `resume_later` (background task, queue on Busy), `/track/stream` (SSE) |
| [web/view.py](../../src/jobhunt/web/view.py) | the view model: `bucket`, `donut`, `log_width`, `overview`, `steps` |
| [web/templates/app.html](../../src/jobhunt/web/templates/app.html) | one page per kind of pause, with a stepper |
| [web/templates/_ui.html](../../src/jobhunt/web/templates/_ui.html), [web/static/](../../src/jobhunt/web/static/) | shared macros and icon sprite; the design system (`console.css`) and the page script (`console.js`) |
| [cli.py](../../src/jobhunt/cli.py) | `run`, `console`, `schedule` |
| [scripts/jobhunt_daily.cmd](../../scripts/jobhunt_daily.cmd), [scripts/notify.ps1](../../scripts/notify.ps1) | the scheduled task's wrapper; the toast |
| [tests/test_runner.py](../../tests/test_runner.py), [tests/test_console.py](../../tests/test_console.py) | the run's steps, caps, failures, lock, queue; every page, every decision, the safety checks, SSE |

## Gotchas we hit

- **The run's triage re-judged the tests' jobs.** A test seeded "qualified"
  verdicts under a made-up rules version; the run's own triage step (rightly)
  judged them again under today's rules, and nothing qualified. The test now
  stamps its verdicts with the current version.
- **Opening an application graph opens the Store**, which builds the
  embeddings model: without an API key (tests) it needs the offline fake.
- **A queued live approval is a trap**: applied without submit permission,
  the submit node ends the thread as "not submitted". Hence `LiveNeedsYou`,
  checked in the queue AND in the console.
- **`TestClient` runs background tasks before it returns**, so a test sees
  the thread already resumed. A real browser did NOT see "working" first, as
  this chapter first claimed: the POST answers in milliseconds, the browser's
  redirect usually arrives before the background task has taken the thread's
  lease, so the page showed the old questions with no self-refresh, and the
  first real Save looked stuck. The console now marks the application as
  working at the click (an in-memory set, cleared when the task ends), hides
  its forms meanwhile and refreshes until the next pause. Found on the first
  real day, measured with a scratch server: POST 0.07 s, task start +0.05 s.
- **"Task was destroyed but it is pending!"** in the console's terminal:
  LangGraph's async Store batches its operations in a background asyncio
  task that nothing awaits on close. `driver.open_store` now cancels and
  awaits it.

## Try it

```powershell
uv run jobhunt run --step discover --step triage   # two steps only
uv run jobhunt run                                 # the whole day (never submits)
uv run jobhunt console --open                      # http://127.0.0.1:8765
uv run jobhunt schedule                            # the schtasks line to install it
uv run pytest tests/test_runner.py tests/test_console.py tests/test_console_view.py -v
```

Experiments:
1. Suppose `step_apply` passed `allow_submit=True` to the threads it starts
   (`driver._run` takes it). Which ADR does that break, and which test in
   `tests/test_runner.py` would you add to catch it?
2. On a scratch copy (`JOBHUNT_HOME` pointing at a copy with a demo
   application, never your real state), remove the token check from
   `checked_form` and open an HTML file containing
   `<form method=post action="http://127.0.0.1:8765/app/1/decide">
   <input name=decision value=reject></form><script>document.forms[0].submit()</script>`
   while the console runs. What happened to #1? Put the check back.
3. Queue a live approval by hand (`queue_request(..., "decide", {"decision":
   "approve"})`) and run `jobhunt run --step requests`. What does the request's
   `result` say?
4. Add `<script>console.log("inline")</script>` to `templates/home.html`,
   reload the console and open the browser's developer console. What stops
   it, and which header says so? Which test in `tests/test_console_view.py`
   fails? Take it out again.
