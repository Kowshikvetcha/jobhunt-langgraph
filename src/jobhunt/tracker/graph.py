"""The tracker graph: replies about your applications, from Gmail (M8).

```mermaid
flowchart LR
    S((START)) --> fetch_mail --> screen
    screen -- "Send x N batches" --> classify --> match
    screen -. "nothing to sort" .-> match
    match --> finish --> E((END))
```

Run it:  uv run jobhunt track            (needs [gmail] token_path)
Studio:  uv run langgraph dev            (graph "tracker"; reads your real Gmail)
Chapter: docs/learn/15-classification-streaming.md · ADR-037, ADR-038
"""

from __future__ import annotations

from langgraph.errors import NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, TimeoutPolicy

from jobhunt.core.context import AppContext
from jobhunt.tracker.nodes import (
    classify,
    classify_failed,
    fetch_mail,
    finish,
    match,
    route_classify,
    screen,
)
from jobhunt.tracker.state import TrackerInput, TrackerOutput, TrackerState

# Same policy as triage's LLM nodes (chapter 06): the provider SDK retries
# 429/5xx itself, so the graph only retries a batch that hung. A batch that
# still fails is recorded by classify_failed: its mail stays pending.
LLM_RETRY = RetryPolicy(max_attempts=2, initial_interval=5.0, retry_on=(NodeTimeoutError,))
LLM_TIMEOUT = TimeoutPolicy(run_timeout=300)


def build(*, retry: RetryPolicy = LLM_RETRY, timeout: TimeoutPolicy | float = LLM_TIMEOUT
          ) -> StateGraph:  # fmt: skip
    builder = StateGraph(
        TrackerState,
        context_schema=AppContext,
        input_schema=TrackerInput,
        output_schema=TrackerOutput,
    )
    builder.add_node("fetch_mail", fetch_mail)
    builder.add_node("screen", screen)
    builder.add_node("classify", classify, retry_policy=retry, timeout=timeout,
                     error_handler=classify_failed)  # fmt: skip
    builder.add_node("match", match)
    builder.add_node("finish", finish)
    builder.add_edge(START, "fetch_mail")
    builder.add_edge("fetch_mail", "screen")
    builder.add_conditional_edges("screen", route_classify, ["classify", "match"])
    builder.add_edge("classify", "match")
    builder.add_edge("match", "finish")
    builder.add_edge("finish", END)
    return builder


# Exported for `langgraph dev` / Studio and `jobhunt diagrams`.
graph = build().compile(name="tracker")
