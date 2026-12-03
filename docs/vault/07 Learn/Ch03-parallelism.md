---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/discover]
source: docs/learn/03-parallelism.md
milestone: M1
aliases: ["Chapter 03", "03 — Parallelism"]
---

# Ch03 — Parallelism: `Send`, reducers and map-reduce

> **Discover fetches ~114 boards and feeds at once with `Send`, merges per-source records with a reducer, reduces in `collect`, and loops once more over newly found boards — while postings go straight to the DB, not through state.**

## The problem
Read 111 ATS boards plus 3 feeds **at the same time**, and give every source its **own outcome record** — the old system read them serially and turned failures into "no jobs".

```mermaid
flowchart LR
    S((START)) --> plan_sources
    plan_sources -- "Send x 114" --> fetch_source
    fetch_source --> collect
    collect -- "Send x M (new boards)" --> fetch_source
    collect -- "nothing to probe" --> finish --> E((END))
```

## Concepts taught
- [[Send fan-out]] — a conditional edge returns a list of `Send(node, payload)`; all run in one super-step; the count is decided at run time.
- [[Nodes and edges]] — a `Send`-started node receives its **payload** (`FetchTask`), not the whole state.
- [[State and reducers]] — `Annotated[list, operator.add]` merges parallel writes; without it `InvalidUpdateError`. Order is not fixed.
- [[Super-step]] — the barrier: `collect` runs once after all tasks.
- [[max_concurrency]] — at most 16 in flight; combined with per-host throttling and ATS interleaving.
- [[Conditional edges]] — the same `dispatch` fans out twice: a bounded loop via `round`.
- [[Input and output schemas]] — `DiscoverInput` (Studio's form), `DiscoverOutput` (what `ainvoke` returns), internal `DiscoverState`.
- Keep big data out of state — postings saved in the map step, idempotently.

## In this repo
- [[discover-graph]] — wiring, `Send` edges
- [[discover-nodes]] — `dispatch`, `fetch_source`, `collect`, `finish`
- [[discover-state]] — schemas, `results` reducer, `FetchTask`
- [[discover-registry]] — `interleave`, `find_candidates`
- [[pkg-discover-sources]] — the ATS fetchers and feeds
- [[core-http]] — `HostThrottle`, response cache
- [[Test suite#test_discover_graph.py]] · graph: [[Discover (graph)]]

## Gotchas we hit
- **Parallel didn't make it fast:** the first run took 52 s; `cProfile` showed 30 s in DB commits and 15 s turning HTML into text. Fixes: JD text in its own table, "last seen" at most daily, a fast entity-decoding pass → ~37 s, ~12 s re-run. *Async hides waiting, not work.*
- **A node with no edges in the diagram** (`__error_handler__fetch_source`) is how LangGraph runs the error handler.
- **Discovery checks existence, not relevance:** a translation-vendor board with hundreds of irrelevant jobs was added; filtering is triage's job.

## Try it
- [[CLI reference#jobhunt discover]] — everything, or `--only <ats>:<board> --no-feeds`, or `--fresh`
- [[CLI reference#jobhunt jobs]] — `--new` for postings first seen last run
- [[CLI reference#jobhunt boards]] — every board, last result, failure streak
- Experiments: `max_concurrency = 1` and time a `--fresh` run; remove the reducer and read the error; in Studio run `discover` with `{"only": ["feed:remotive"]}`.

## ADRs
- [[ADR-010-http-client]] · [[ADR-011-postings-out-of-state]] · [[ADR-013-board-registry]]

## Next chapter
→ [[Ch04-reliability]]

## Related
- [[Learn MOC]]
- [[Discover (graph)]]
- [[Domain database]]
- [[lib-httpx]]
