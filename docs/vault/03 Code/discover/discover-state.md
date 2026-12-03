---
type: module
tags: [jobhunt/module, jobhunt/discover, jobhunt/state]
source: src/jobhunt/discover/state.py
milestone: M1
aliases: [discover/state.py, jobhunt.discover.state, DiscoverState, FetchTask, SourceResult]
---
# discover-state

> The state schemas of the discover graph: what callers pass in, what nodes share, what `ainvoke()` returns, and the private payload of one parallel fetch.

## Purpose
Defines four `TypedDict`s with four jobs ([[Input and output schemas]]): `DiscoverInput` (Studio
renders it as the input form), `DiscoverState` (shared by nodes), `DiscoverOutput` (the return
value), and `FetchTask`, which is **not** graph state but the payload of one `Send("fetch_source", task)`.
What is deliberately absent: job descriptions. Fetch tasks write them straight to the database and
return only counts ([[ADR-011-postings-out-of-state]]).

## Where it sits
Used by [[discover-graph]] (schemas passed to `StateGraph`) and [[discover-nodes]]; `Source` is also
built by [[discover-registry]].

## Key contents
| Name | Kind | What it is |
|---|---|---|
| `Source` | TypedDict | something to fetch: board, feed or site |
| `SourceResult` | TypedDict | one fetch's outcome = that source's health record for the run |
| `FetchTask` | TypedDict | the `Send` payload: one source plus run id and round |
| `DiscoverInput` | TypedDict (`total=False`) | what a caller may pass |
| `DiscoverOutput` | TypedDict | `run_id`, `summary` |
| `DiscoverState` | TypedDict | the graph state (below) |

### `Source`
| Field | Type | Meaning |
|---|---|---|
| `id` | `str` | `"<ats>:<token>"`, `"feed:<name>"` or `"site:naukri"` |
| `kind` | `"board" \| "feed" \| "site"` | which fetcher family |
| `name` | `str` | the ATS, the feed or the site |
| `token` | `NotRequired[str]` | board tenant |
| `origin` | `"curated" \| "discovered" \| "candidate" \| "feed" \| "site"` | where it came from |
| `found_in` | `NotRequired[str]` | candidates only: job id whose text linked to it |

### `SourceResult`
`source_id`, `kind`, `name`, `token`, `origin`, `found_in` (optional), `round: int`,
`status: "ok" | "empty" | "not_found" | "error"`, `jobs_seen: int`, `jobs_new: int`,
`error: str | None`, `duration_ms: int | None`.

### `FetchTask`
`source: Source`, `run_id: str`, `round: int`.

## State keys (`DiscoverState`)
| Key | Type | Reducer | Set by |
|---|---|---|---|
| `only` | `NotRequired[list[str]]` | last value | input: source ids to fetch |
| `include_feeds` | `NotRequired[bool]` | last value | input (default True) |
| `include_sites` | `NotRequired[bool]` | last value | input: Naukri if `[naukri] enabled` (default True) |
| `discovery` | `NotRequired[bool]` | last value | input: probe new boards (default True) |
| `run_id` | `NotRequired[str]` | last value | `plan_sources` |
| `round` | `NotRequired[int]` | last value | `plan_sources` (0), `collect` (+1); 0 = known sources, 1 = probes |
| `sources` | `NotRequired[list[Source]]` | last value | `plan_sources` |
| `candidates` | `NotRequired[list[Source]]` | last value | `plan_sources` ([]), `collect` |
| `results` | `Annotated[list[SourceResult], operator.add]` | **`operator.add`** (concatenate) | every `fetch_source` / `scan_site` task and `fetch_failed` |
| `summary` | `NotRequired[dict[str, Any]]` | last value | `finish` |

`DiscoverInput` has the four input keys; `DiscoverOutput` exposes only `run_id` and `summary`.

## Design decisions
- [[ADR-011-postings-out-of-state]] — state holds ids, statuses and counts, never postings.
- [[ADR-012-fan-out-failures]] — `results` gets one record per source, success or failure.

## Concepts used
[[State and reducers]] · [[Input and output schemas]] · [[Send fan-out]] · [[Super-step]]

## Libraries
[[lib-langgraph]] · [[lib-python-stdlib]] (`typing_extensions.TypedDict`, `operator`).

## Tests
[[Test suite#test_discover_graph.py]]

## Gotchas
- `# LEARN:` `results` is a **reducer**: dozens of fetch tasks write it in the same super-step. Without `operator.add`, LangGraph raises `InvalidUpdateError` (several writes to one key in one step). The concatenation order is not fixed.
- `# LEARN:` `FetchTask` is a node's *private input*, delivered by `Send`; the node never sees the rest of the state.
- The module docstring estimates "~25 MB of text" per run; [[ADR-011-postings-out-of-state]] and [[Ch03-parallelism]] say ~135 MB. Either way the point stands.

## Related
[[discover-graph]] · [[discover-nodes]] · [[discover-registry]] · [[pkg-discover]] · [[Discover (graph)]] · [[Ch03-parallelism]]
