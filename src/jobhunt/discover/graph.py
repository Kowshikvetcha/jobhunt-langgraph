"""The discover graph: fetch every board and feed in parallel, then probe new boards.

```mermaid
flowchart LR
    S((START)) --> plan_sources
    plan_sources -- "Send x N" --> fetch_source
    plan_sources -- "Send (Naukri, in your browser)" --> scan_site
    fetch_source --> collect
    scan_site --> collect
    collect -- "Send x M (new boards)" --> fetch_source
    plan_sources -. "nothing to fetch" .-> finish
    collect -- "no candidates" --> finish --> E((END))
```

Run it:  uv run jobhunt discover
Studio:  uv run langgraph dev   (graph "discover"; real HTTP, writes state/jobhunt.db)
Chapters: docs/learn/03-parallelism.md, docs/learn/04-reliability.md (idle timeouts, M7)
"""

from __future__ import annotations

from langgraph.errors import NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, TimeoutPolicy

from jobhunt.core.context import AppContext
from jobhunt.core.http import TransientHTTPError
from jobhunt.core.settings import NaukriSettings
from jobhunt.discover.nodes import (
    collect,
    dispatch,
    fetch_failed,
    fetch_source,
    finish,
    plan_sources,
    scan_site,
)
from jobhunt.discover.state import DiscoverInput, DiscoverOutput, DiscoverState

# LEARN: RetryPolicy re-runs a failed node attempt after a growing pause:
# 2 s, then 6 s (initial_interval x backoff_factor^n, plus jitter).
# `retry_on` is EXPLICIT: only failures that can succeed later. Listing it
# replaces LangGraph's default rule, which would also have retried timeouts —
# so NodeTimeoutError is listed too (scripts/spikes/send_retry_error_handler.py).
FETCH_RETRY = RetryPolicy(
    max_attempts=3,
    initial_interval=2.0,
    backoff_factor=3.0,
    retry_on=(TransientHTTPError, NodeTimeoutError),
)

# LEARN: a hard cap per attempt. It covers the whole attempt, including time
# spent waiting for the host's politeness gap (core/http.py), so it is generous;
# each HTTP request also has its own 30 s timeout.
FETCH_TIMEOUT = TimeoutPolicy(run_timeout=180)


def site_timeout(cfg: NaukriSettings) -> TimeoutPolicy:
    """The Naukri scan's limits (chapter 04, ADR-035).

    LEARN: idle_timeout + refresh_on="heartbeat": the clock restarts each time
    the node calls runtime.heartbeat() (after every page that loads), so a long
    healthy scan runs on and a hung page stops it. run_timeout is a hard cap
    that heartbeats never extend. ("auto" would also count stream writes and
    other graph events as progress; here only a loaded page counts.)
    """
    return TimeoutPolicy(run_timeout=cfg.scan_max_minutes * 60,
                         idle_timeout=cfg.scan_idle_seconds, refresh_on="heartbeat")  # fmt: skip


# A browser scan is never retried by the graph: it already saved what it read,
# and a login page or bot check will not go away by asking again.
SITE_RETRY = RetryPolicy(max_attempts=1)


def build(
    *,
    retry: RetryPolicy = FETCH_RETRY,
    timeout: TimeoutPolicy | float = FETCH_TIMEOUT,
    site: TimeoutPolicy | None = None,
) -> StateGraph:
    """The uncompiled builder (tests pass a fast retry policy and short timeouts;
    the CLI passes the scan limits from your [naukri] settings)."""
    builder = StateGraph(
        DiscoverState,
        context_schema=AppContext,
        input_schema=DiscoverInput,
        output_schema=DiscoverOutput,
    )
    builder.add_node("plan_sources", plan_sources)
    builder.add_node(
        "fetch_source",
        fetch_source,
        retry_policy=retry,
        timeout=timeout,
        error_handler=fetch_failed,
    )
    builder.add_node(
        "scan_site",
        scan_site,
        retry_policy=SITE_RETRY,
        timeout=site or site_timeout(NaukriSettings()),
        error_handler=fetch_failed,
    )
    builder.add_node("collect", collect)
    builder.add_node("finish", finish)

    builder.add_edge(START, "plan_sources")
    # The list names every node dispatch() can lead to (Sends count as
    # "fetch_source"), so the drawn diagram is complete.
    builder.add_conditional_edges("plan_sources", dispatch, ["fetch_source", "scan_site", "finish"])
    builder.add_edge("fetch_source", "collect")
    builder.add_edge("scan_site", "collect")
    builder.add_conditional_edges("collect", dispatch, ["fetch_source", "finish"])
    builder.add_edge("finish", END)
    return builder


# Exported for `langgraph dev` / Studio and `jobhunt diagrams`.
graph = build().compile(name="discover")
