"""State of the discover graph, and the payload each parallel fetch receives.

LEARN: three schemas, three jobs (docs/learn/03-parallelism.md):
* `DiscoverInput`  — what a caller may pass in (Studio renders it as the form).
* `DiscoverState`  — everything the graph's nodes share while it runs.
* `DiscoverOutput` — what `ainvoke()` returns.
And a fourth, `FetchTask`, which is NOT graph state: it is the private input of
one `fetch_source` task, delivered by `Send("fetch_source", task)`.

What is deliberately NOT here: job descriptions. A run sees thousands of
postings (~25 MB of text). Fetch tasks write them straight to the database and
return only counts, so the state — and every trace — stays small (ADR-011).
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, NotRequired

from typing_extensions import TypedDict


class Source(TypedDict):
    """Something to fetch: an ATS board, a remote feed, or a site read in your
    browser (Naukri, M7)."""

    id: str  # "greenhouse:acme", "feed:remotive" or "site:naukri"
    kind: Literal["board", "feed", "site"]
    name: str  # the ATS ("greenhouse"), the feed ("remotive") or the site ("naukri")
    token: NotRequired[str]  # board tenant, e.g. "acme"
    origin: Literal["curated", "discovered", "candidate", "feed", "site"]
    found_in: NotRequired[str]  # candidates: id of the job whose text linked to it


class SourceResult(TypedDict):
    """One fetch's outcome — the health record of that source for this run."""

    source_id: str
    kind: Literal["board", "feed", "site"]
    name: str
    token: str
    origin: str
    found_in: NotRequired[str | None]
    round: int
    status: Literal["ok", "empty", "not_found", "error"]
    jobs_seen: int
    jobs_new: int
    error: str | None
    duration_ms: int | None


class FetchTask(TypedDict):
    """The `Send` payload: one source plus what the fetch needs to know."""

    source: Source
    run_id: str
    round: int


class DiscoverInput(TypedDict, total=False):
    only: list[str]  # source ids to fetch, e.g. ["greenhouse:acme", "feed:remotive"]
    include_feeds: bool  # default True
    include_sites: bool  # Naukri in your browser, if [naukri] enabled; default True
    discovery: bool  # probe new boards found in job descriptions; default True


class DiscoverOutput(TypedDict):
    run_id: str
    summary: dict[str, Any]


class DiscoverState(TypedDict):
    # input
    only: NotRequired[list[str]]
    include_feeds: NotRequired[bool]
    include_sites: NotRequired[bool]
    discovery: NotRequired[bool]
    # set by plan_sources / collect
    run_id: NotRequired[str]
    round: NotRequired[int]  # 0 = known sources, 1 = probes of new boards
    sources: NotRequired[list[Source]]
    candidates: NotRequired[list[Source]]
    # LEARN: a REDUCER. Dozens of fetch tasks run in the same super-step and each
    # returns {"results": [its record]}. Without a reducer, LangGraph would
    # reject several writes to one key in one step (InvalidUpdateError);
    # `operator.add` concatenates the lists instead, in no particular order.
    results: Annotated[list[SourceResult], operator.add]
    summary: NotRequired[dict[str, Any]]
