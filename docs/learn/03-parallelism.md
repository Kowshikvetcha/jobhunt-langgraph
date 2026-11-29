# 03 — Parallelism: `Send`, reducers and map-reduce

## The problem

The pipeline starts by reading every job board you follow: 111 ATS boards
(Greenhouse, Lever, Ashby, ...) plus 3 remote-job feeds. The old system read
them one after another, and when a board failed it returned an empty list, so
"the board is down" looked exactly like "the board has no jobs".

We want the opposite on both counts: fetch many boards **at the same time**,
and give every board its **own outcome record**, success or failure.

That is the *map-reduce* shape: map one task over many items in parallel, then
reduce the results in one place. In LangGraph it is built from `Send` (the map)
and a reducer plus a downstream node (the reduce).

```mermaid
flowchart LR
    S((START)) --> plan_sources
    plan_sources -- "Send x 114" --> fetch_source
    fetch_source --> collect
    collect -- "Send x M (new boards)" --> fetch_source
    collect -- "nothing to probe" --> finish --> E((END))
```

Official docs: [Graph API — Send](https://docs.langchain.com/oss/python/langgraph/graph-api),
[Use the Graph API — map-reduce](https://docs.langchain.com/oss/python/langgraph/use-graph-api),
[Workflows — orchestrator-worker](https://docs.langchain.com/oss/python/langgraph/workflows-agents).

## The concepts

### 1. Fan-out: a conditional edge that returns `Send`s

```python
def dispatch(state) -> list[Send] | Literal["finish"]:
    todo = state["sources"] if state["round"] == 0 else state["candidates"]
    if not todo:
        return "finish"
    return [Send("fetch_source", FetchTask(source=s, run_id=..., round=...)) for s in todo]

builder.add_conditional_edges("plan_sources", dispatch, ["fetch_source", "finish"])
```

- A conditional edge (chapter 01) usually returns one node name. It may instead
  return a **list of `Send` objects**. Each `Send(node, payload)` starts one
  task of `node` with `payload` as its input.
- Every task started this way runs in the **same super-step**, so they run
  in parallel.
- How many tasks you get is decided **at run time** (114 today, 120 next
  week). Edges fixed at build time can't do that.
- The list `["fetch_source", "finish"]` tells LangGraph every node `dispatch`
  can lead to, so the drawn diagram is complete.

### 2. A node whose input is not the graph state

```python
async def fetch_source(task: FetchTask, runtime: Runtime[AppContext]) -> dict:
    ...
    return {"results": [one_record]}
```

A node started by `Send` receives **the payload**, not the whole state. A
`FetchTask` holds one source plus the run id. The node knows nothing about the
other 113 boards, which keeps it simple and testable on its own. What it
*returns* is still an ordinary update to the shared graph state.

### 3. Reducers merge parallel writes

```python
class DiscoverState(TypedDict):
    results: Annotated[list[SourceResult], operator.add]
```

114 tasks write the key `results` in the same super-step. Without a reducer,
LangGraph raises `InvalidUpdateError`, because it has no way to know which
write should win. `operator.add` concatenates the lists instead. The order is
not fixed, so nothing downstream may depend on it.

`add_edge("fetch_source", "collect")` then runs `collect` **once**, in the
next super-step, after *all* tasks have finished. The super-step boundary is
the barrier, and that is the reduce step. You don't need to count tasks or
wait on anything yourself.

### 4. How many at once: `max_concurrency`

```python
graph.astream(inputs, config={"max_concurrency": 16}, ...)
```

All 114 tasks belong to one super-step, but at most 16 run at a time. Two
details make that cap work well here:

- **Per-host politeness.** `core/http.py: HostThrottle` spaces requests to the
  *same host* (Greenhouse 0.5 s, others 1 s). Different hosts never wait for
  each other.
- **Interleaving.** `registry.interleave()` orders the sources round-robin by
  ATS (`gh, lever, ashby, gh, lever, ...`). Otherwise 16 Greenhouse boards
  would hold all 16 slots while waiting in one host's queue.

### 5. One routing function, two fan-outs: a bounded loop

`collect` looks at the job descriptions first seen in this run, finds links to
ATS boards nobody knows yet, and puts them in `candidates`. The same
`dispatch` function then fans out again, this time over the candidates:

```
round 0: plan_sources -> Send x 114 -> collect (finds 1 candidate)
round 1:                 Send x 1   -> collect (finds none) -> finish
```

`round` is a plain integer in state. `collect` only looks for candidates in
round 0, so the loop runs at most twice. A probed board with at least one
posting becomes a *discovered* board and is swept with the others from the
next run on.

### 6. Input, output and internal schemas

```python
StateGraph(DiscoverState, input_schema=DiscoverInput, output_schema=DiscoverOutput, ...)
```

- `DiscoverInput` (`only`, `include_feeds`, `discovery`) is what callers may
  pass in. Studio renders it as the input form.
- `DiscoverOutput` (`run_id`, `summary`) is all `ainvoke()` returns.
- `DiscoverState` holds everything the nodes share. It stays internal.

### 7. Keep big data out of state

A run sees ~19,000 postings, about 135 MB of job-description text. If that
went through the `results` reducer, it would sit in graph state and then in
every trace. From M3 on, a checkpointer would also write it to disk after
every super-step. So **the map step saves postings straight to the database**
and returns only counts. State holds ids, counts and statuses ([ADR-011](../decisions/ADR-011-postings-out-of-state.md)).

The price: `fetch_source` now has a side effect, and LangGraph may run a node
again on retry. That is safe only because the write is **idempotent**
(chapter 04).

## In this repo

| File | What to look at |
|---|---|
| [discover/graph.py](../../src/jobhunt/discover/graph.py) | the wiring: `Send` edges, retry, timeout, error handler |
| [discover/nodes.py](../../src/jobhunt/discover/nodes.py) | `dispatch` (fan-out), `fetch_source` (map), `collect` (reduce), `finish` |
| [discover/state.py](../../src/jobhunt/discover/state.py) | input/output/internal schemas, the `results` reducer, `FetchTask` |
| [discover/registry.py](../../src/jobhunt/discover/registry.py) | what to fetch, `interleave`, `find_candidates` |
| [discover/sources/](../../src/jobhunt/discover/sources/) | the 7 ATS fetchers and 3 feeds, ported from the old repo |
| [core/http.py](../../src/jobhunt/core/http.py) | async HTTP client, per-host throttle, response cache |
| [tests/test_discover_graph.py](../../tests/test_discover_graph.py) | the graph end to end on a fake network |
| [docs/graphs/discover.md](../graphs/discover.md) | the diagram LangGraph draws |

## Gotchas we hit

- **Parallel didn't make it fast, because the network wasn't the bottleneck.**
  The first real run took 52 s for 114 sources. `cProfile` showed where the
  time really went: 30 s in database commits and 15 s turning HTML into text.
  Fetching wasn't the cost. Two fixes followed:
  - Move job descriptions to their own table and refresh "last seen" at most
    once a day, instead of rewriting 135 MB per run.
  - Decode the common HTML entities in one fast pass before `html.unescape`.

  A network run now takes ~37 s, and a re-run the same day ~12 s. Lesson:
  async parallelism hides *waiting*, not *work*. CPU and disk time still add
  up, and the profiler shows which one you have.
- **The diagram shows a node with no edges, `__error_handler__fetch_source`.**
  That is how LangGraph runs the error handler (chapter 04). It isn't a bug in
  the wiring.
- **Discovery checks that a board exists, not that it's relevant.** The first
  run found and added a translation-vendor board with 477 jobs that don't fit
  this user. Filtering by fit is M2's job.

## Try it

```powershell
uv run jobhunt discover                          # everything; prints one line per source
uv run jobhunt discover --only greenhouse:gitlab --no-feeds
uv run jobhunt discover --fresh                  # ignore the 6-hour HTTP cache
uv run jobhunt jobs --new                        # postings first seen in the last run
uv run jobhunt boards                            # every board, its last result, failure streak
uv run pytest tests/test_discover_graph.py -v
```

Experiments:
1. Set `max_concurrency = 1` in `data/preferences.toml` (`[discover]`) and time a `--fresh` run.
2. Remove the reducer (`results: list[SourceResult]`) and run the tests. Read the error.
3. In Studio (`uv run langgraph dev`, graph `discover`), run with input `{"only": ["feed:remotive"]}` and watch the super-steps.
