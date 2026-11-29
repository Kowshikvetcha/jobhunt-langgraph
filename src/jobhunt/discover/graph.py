"""The discover graph: fetch every board and feed in parallel, then probe new boards.

```mermaid
flowchart LR
    S((START)) --> plan_sources
    plan_sources -- "Send x N" --> fetch_source
    fetch_source --> collect
    collect -- "Send x M (new boards)" --> fetch_source
    plan_sources -. "nothing to fetch" .-> finish
    collect -- "no candidates" --> finish --> E((END))
```

Run it:  uv run jobhunt discover
Studio:  uv run langgraph dev   (graph "discover"; real HTTP, writes state/jobhunt.db)
Chapters: docs/learn/03-parallelism.md, docs/learn/04-reliability.md
"""

from __future__ import annotations

from langgraph.errors import NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, TimeoutPolicy

from jobhunt.core.context import AppContext
from jobhunt.core.http import TransientHTTPError
from jobhunt.discover.nodes import (
    collect,
    dispatch,
    fetch_failed,
    fetch_source,
    finish,
    plan_sources,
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


def build(
    *, retry: RetryPolicy = FETCH_RETRY, timeout: TimeoutPolicy | float = FETCH_TIMEOUT
) -> StateGraph:
    """The uncompiled builder (tests pass a fast retry policy and short timeout)."""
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
    builder.add_node("collect", collect)
    builder.add_node("finish", finish)

    builder.add_edge(START, "plan_sources")
    # The list names every node dispatch() can lead to (Sends count as
    # "fetch_source"), so the drawn diagram is complete.
    builder.add_conditional_edges("plan_sources", dispatch, ["fetch_source", "finish"])
    builder.add_edge("fetch_source", "collect")
    builder.add_conditional_edges("collect", dispatch, ["fetch_source", "finish"])
    builder.add_edge("finish", END)
    return builder


# Exported for `langgraph dev` / Studio and `jobhunt diagrams`.
graph = build().compile(name="discover")
