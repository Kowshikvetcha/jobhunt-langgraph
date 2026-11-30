# 04 — Reliability: retries, timeouts, error handlers, errors as data

## The problem

Out of 114 sources, something fails every few days: a 429 from a busy API, a
board that moved, a feed that changed its JSON. The old system handled every
failure the same way, by returning `[]`. That had three bad effects:

- A flaky API dropped that day's jobs from that board.
- A board that had moved stayed in the list forever, apparently "empty".
- A parsing bug was invisible.

Reliability here means three things: retry what may succeed later, never
retry what won't, and **record every outcome**, so that "failed" and "empty"
are different facts.

Official docs: [Use the Graph API — retries](https://docs.langchain.com/oss/python/langgraph/use-graph-api),
[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api). Node timeouts and
error handlers are recent additions (langgraph 1.2). Their exact behaviour is
pinned by [scripts/spikes/send_retry_error_handler.py](../../scripts/spikes/send_retry_error_handler.py)
and the tests.

## The concepts

### 1. Sort failures before handling them

| Failure | Example | Handled by | Recorded as |
|---|---|---|---|
| **Expected outcome** | board answers 404 | caught in the node, returned as data | `not_found` |
| **Transient** | 429, 503, network timeout | raised, then `RetryPolicy` tries again | `ok` after a retry, or `error` |
| **Permanent / bug** | 403, JSON of the wrong shape, `KeyError` | raised, then the error handler | `error` with the exception text |
| **Hang** | a request that never ends | `TimeoutPolicy` cancels it, then retry, then the handler | `error` (`NodeTimeoutError`) |

The rule from chapter 01 still holds: *expected failures are data*. A 404
isn't an accident; it's an answer, so `fetch_source` catches `BoardNotFound`
and returns a `not_found` record. Everything else is raised, and the policies
below decide what happens next.

### 2. `RetryPolicy`: retry only what can succeed later

```python
FETCH_RETRY = RetryPolicy(
    max_attempts=3, initial_interval=2.0, backoff_factor=3.0,
    retry_on=(TransientHTTPError, NodeTimeoutError),
)
builder.add_node("fetch_source", fetch_source, retry_policy=FETCH_RETRY, ...)
```

- A retry re-runs the **whole node attempt** after a pause:
  `initial_interval × backoff_factor^n` (2 s, then 6 s), plus random jitter.
- `retry_on` lists the exceptions worth retrying. Retrying a 403 or a parsing
  bug only wastes time and hides the real problem.
- The HTTP client never retries on its own. It raises
  `TransientHTTPError` and leaves the decision to the graph
  ([ADR-010](../decisions/ADR-010-http-client.md)), so retries are configured
  in one place and show up in traces and Studio.

### 3. `TimeoutPolicy`: a cap per attempt

```python
FETCH_TIMEOUT = TimeoutPolicy(run_timeout=180)
builder.add_node("fetch_source", ..., timeout=FETCH_TIMEOUT)
```

- `run_timeout` is a hard wall-clock cap for one attempt. `idle_timeout` is
  an alternative: it fires only after a period with no progress signal (or
  `runtime.heartbeat()`).
- A timed-out attempt raises `NodeTimeoutError`, which is retried here like
  any transient failure.
- Timeouts work by **cancelling the coroutine**. A node stuck in blocking,
  synchronous code (`time.sleep`, a CPU loop) can't be cancelled until it
  yields. That is one more reason blocking work goes through
  `asyncio.to_thread` (ADR-005).
- `Send("fetch_source", task, timeout=...)` can override the timeout for one
  task.

### 4. Error handlers: one failure, one record, no crash

```python
async def fetch_failed(task: FetchTask, error: NodeError) -> Command:
    record = _result(task, "error", error=f"{type(error.error).__name__}: {error.error}")
    return Command(update={"results": [record]}, goto="collect")

builder.add_node("fetch_source", fetch_source, ..., error_handler=fetch_failed)
```

Once a `fetch_source` task has failed for good (retries used up, or an
exception `retry_on` doesn't cover), LangGraph calls the handler:

- The handler receives **the failed task's own input** (its `FetchTask`) and
  a `NodeError` (`.node`, `.error`).
- Its update **replaces** the failed task's update. The other 113 tasks are
  unaffected, and the run continues.
- If the handler itself raises, the run fails. Keep handlers trivial.

Before 1.2, the usual pattern was a `try/except` inside every node. A handler
keeps the node focused on the happy path and the expected outcomes, and it
works *with* the retry policy instead of fighting it.

### 5. Idempotent writes make retries safe

A retry re-runs the whole node, so anything the first attempt already did
happens again. `fetch_source` writes postings to SQLite, and that write is
idempotent:

- `INSERT ... ON CONFLICT(id) DO UPDATE` saves each posting once, however
  many times it is written.
- `RETURNING first_run_id` tells "new" from "seen before" without a separate
  `SELECT`, so the counts stay right on a retry.
- A job description is overwritten only by a *longer* one.

The same rule will matter far more in M6b, where the side effect is
submitting an application.

### 6. Health is data

Every result lands in `source_runs`: one row per source per run, with status,
counts, error text and duration. The `boards` table tracks each board's last
result and its **failure streak**:

- A curated board that keeps failing shows up in `jobhunt boards` for you to
  fix or remove.
- A *discovered* board that answers 404 three runs in a row is retired
  automatically ([ADR-013](../decisions/ADR-013-board-registry.md)).

### 7. Long nodes: an idle timeout and heartbeats (M7)

A Naukri scan ([ADR-035](../decisions/ADR-035-naukri-scan-in-the-browser.md))
is one node that reads a dozen search pages and opens dozens of postings in a
browser, with human-paced pauses: 10-40 minutes. A `run_timeout` short enough
to catch a hung page would kill every healthy scan; one long enough for a
healthy scan would let a hung page block the run for 40 minutes.

`TimeoutPolicy` has a second clock for this:

```python
# discover/graph.py
TimeoutPolicy(run_timeout=40 * 60,      # hard cap: never extended
              idle_timeout=180,          # this long without progress -> cancelled
              refresh_on="heartbeat")    # only runtime.heartbeat() counts as progress

# discover/nodes.py: scan_site, after every page that loads
runtime.heartbeat()
runtime.stream_writer({"source": "site:naukri", "page": 3, "of": 12, ...})
```

- **`refresh_on="heartbeat"`** restarts the idle clock only on explicit
  heartbeats. With `"auto"`, other graph events count as progress too. In an
  M7 spike, a node that wrote to the custom stream every 0.4 s but never
  called `heartbeat()` was cancelled after its 1 s idle limit under
  `"heartbeat"`, while its twin that did call it ran to the end: reporting
  progress is not the same as making it.
- **Cancellation is cooperative** (asyncio). Playwright's awaits are
  cancellable, and `async with browser.page()` closes the tab and releases the
  lock on the way out. A blocking `time.sleep()` would delay it.
- **A cancelled scan keeps its work**: postings are saved after each search
  page, and the node's error handler (the same `fetch_failed`) turns the
  `NodeTimeoutError` into an `error` record. No retry
  (`RetryPolicy(max_attempts=1)`): a login page will not go away by asking again.
- **One fan-out, different nodes.** `dispatch` returns
  `Send("scan_site", ...)` for the site and `Send("fetch_source", ...)` for
  boards and feeds; each node keeps its own retry and timeout policy, and
  `collect` still runs once, after all of them.
- **Progress as a stream.** `runtime.stream_writer(...)` emits on the
  `"custom"` stream mode; the CLI asks for two modes at once
  (`stream_mode=["updates", "custom"]`) and gets `(mode, chunk)` pairs.
  Docs: [Streaming](https://docs.langchain.com/oss/python/langgraph/streaming).

## In this repo

| File | What to look at |
|---|---|
| [discover/graph.py](../../src/jobhunt/discover/graph.py) | `FETCH_RETRY`, `FETCH_TIMEOUT`, `error_handler=`; `site_timeout()` and `SITE_RETRY` (M7) |
| [discover/nodes.py](../../src/jobhunt/discover/nodes.py) | `scan_site`: `runtime.heartbeat()`, `runtime.stream_writer` (M7) |
| [discover/nodes.py](../../src/jobhunt/discover/nodes.py) | `fetch_source` (expected outcome caught), `fetch_failed` (handler) |
| [discover/sources/base.py](../../src/jobhunt/discover/sources/base.py) | `BoardNotFound`, `SourceError`, `get_json` |
| [core/http.py](../../src/jobhunt/core/http.py) | `TransientHTTPError`: which HTTP failures are transient |
| [core/jobs.py](../../src/jobhunt/core/jobs.py) | idempotent `upsert_postings`, `record_round` (health, streaks) |
| [scripts/spikes/send_retry_error_handler.py](../../scripts/spikes/send_retry_error_handler.py) | 7 questions about retries, timeouts and handlers, answered by running them |
| [tests/test_discover_graph.py](../../tests/test_discover_graph.py) | retry once, no retry for bugs, timeout, every source failing |
| [tests/test_naukri_source.py](../../tests/test_naukri_source.py) | a page that never loads stopped by the idle timeout; the progress stream (M7) |

## Gotchas we hit

- **An explicit `retry_on` replaces the default rule.** LangGraph's default
  retries most errors, including `NodeTimeoutError`. As soon as we listed our
  own exceptions, timeouts stopped being retried until we added
  `NodeTimeoutError` to the list. The spike prints this.
- **The error handler runs as a separate node with no edges.** It shows up as
  `__error_handler__fetch_source`. When *some* fetches failed, `collect` ran
  anyway, triggered by the successful ones. When *every* fetch failed (no
  network), nothing triggered `collect`: the run ended silently, with no
  health records and no summary. The fix is the `goto="collect"` in the
  handler's `Command`. The spike and `test_every_source_failing_still_finishes`
  prove that `collect` still runs exactly once in both cases.
- **The time limit includes waiting in line for a host.** If 30 tasks queue
  behind Greenhouse's 0.5 s gap, the last one waits ~15 s before its first
  byte. Hence the generous 180 s cap, with a 30 s timeout per HTTP request
  underneath.
- **A long node needs its own clock** (M7). Giving the Naukri scan the boards'
  180 s `run_timeout` would cancel every real scan; giving it 40 minutes would
  let one hung page block discover for 40 minutes. `idle_timeout` with
  heartbeats does both jobs; `test_a_page_that_never_loads_is_stopped_by_the_idle_timeout`
  pins it (2 s idle in the test).
- **Commits, not requests, were the slow part** (see chapter 03). Two choices
  came out of it ([ADR-011](../decisions/ADR-011-postings-out-of-state.md)):
  - Data that can be fetched again uses SQLite `synchronous=NORMAL`: a power
    cut may lose the last commit but can't corrupt the file.
  - Records that must survive a power cut (submits, M6) keep `FULL`.

## Try it

```powershell
uv run python scripts/spikes/send_retry_error_handler.py   # the behaviours above, live
uv run jobhunt boards                                       # failure streaks
uv run pytest tests/test_discover_graph.py -k "fail or timeout" -v
```

Experiments:
1. Add `"no-such-board-xyz"` to the `"greenhouse"` list in `data/boards.json`,
   then run `uv run jobhunt discover --only greenhouse:no-such-board-xyz --no-feeds`.
   You get a `not_found` row (not an error, no retries), and `jobhunt boards`
   shows its failure streak. Remove it afterwards.
2. Turn off Wi-Fi and run `uv run jobhunt discover --fresh`. Every source
   becomes an `error` row with `TransientHTTPError` after two retries (2 s, then
   6 s), and the summary still prints.
3. Remove `NodeTimeoutError` from `retry_on` in the test's `FAST_RETRY` and run
   `test_hanging_source_times_out_is_retried_then_recorded`. Which assertion
   fails, and why?
4. Remove `goto="collect"` from `fetch_failed` and run
   `test_every_source_failing_still_finishes`.
5. (M7) In the `scan()` helper of `tests/test_naukri_source.py`, set
   `idle_timeout=0.05` and run `pytest tests/test_naukri_source.py -k scan`.
   A healthy scan is now cancelled between two page loads: what does the
   source's record say, and which postings were kept anyway?
