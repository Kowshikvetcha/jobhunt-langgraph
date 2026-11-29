"""The triage graph: rules first, then an LLM fit assessment, then a judge.

```mermaid
flowchart LR
    S((START)) --> select_jobs
    select_jobs -- "Send x N (list-only boards)" --> fetch_jd --> apply_rules
    select_jobs -. "no JD to fetch" .-> apply_rules
    apply_rules -- "Send x M (passed the rules)" --> assess_fit --> review
    apply_rules -. "none passed" .-> finish
    review -- "Send x K (borderline)" --> judge --> finish
    review -. "none borderline" .-> finish
    finish --> E((END))
```

Run it:  uv run jobhunt triage
Studio:  uv run langgraph dev   (graph "triage"; real LLM calls, no LLM cache)
Chapters: docs/learn/05-llm-nodes.md, docs/learn/06-models-judges-cost.md
"""

from __future__ import annotations

from langgraph.errors import NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.types import CachePolicy, RetryPolicy, TimeoutPolicy

from jobhunt.core.context import AppContext
from jobhunt.core.http import TransientHTTPError
from jobhunt.triage.nodes import (
    apply_rules,
    assess_failed,
    assess_fit,
    fetch_jd,
    fetch_jd_failed,
    finish,
    fit_cache_key,
    judge,
    judge_cache_key,
    judge_failed,
    review,
    route_fit,
    route_jd,
    route_judge,
    select_jobs,
)
from jobhunt.triage.state import TriageInput, TriageOutput, TriageState

# HTTP (fetch_jd): same policy as discover (ADR-012).
HTTP_RETRY = RetryPolicy(
    max_attempts=3, initial_interval=2.0, backoff_factor=3.0,
    retry_on=(TransientHTTPError, NodeTimeoutError),
)  # fmt: skip

# LLM nodes: the provider SDK already retries 429/5xx itself (max_retries in
# config/models.toml, honouring Retry-After). Retrying those again here would
# multiply the attempts, so the graph only retries a node that hung.
# BudgetExceeded is deliberately NOT retried: the error handler records it.
LLM_RETRY = RetryPolicy(max_attempts=2, initial_interval=5.0, retry_on=(NodeTimeoutError,))
LLM_TIMEOUT = TimeoutPolicy(run_timeout=300)  # includes waiting for the rate limiter

DAY = 24 * 3600


def build(
    *,
    cache_days: int = 30,
    http_retry: RetryPolicy = HTTP_RETRY,
    llm_retry: RetryPolicy = LLM_RETRY,
    llm_timeout: TimeoutPolicy | float = LLM_TIMEOUT,
) -> StateGraph:
    """The uncompiled builder. Compile it with `cache=` to enable LLM caching:
    `build().compile(cache=SqliteCache(path="state/llm_cache.db"))` (the CLI does)."""
    ttl = cache_days * DAY if cache_days else None
    builder = StateGraph(
        TriageState,
        context_schema=AppContext,
        input_schema=TriageInput,
        output_schema=TriageOutput,
    )
    builder.add_node("select_jobs", select_jobs)
    builder.add_node(
        "fetch_jd", fetch_jd, retry_policy=http_retry, timeout=120, error_handler=fetch_jd_failed
    )
    builder.add_node("apply_rules", apply_rules)
    # LEARN: CachePolicy on a node. Same key -> the node is skipped and its
    # earlier update is replayed. Works only because assess_fit and judge are
    # PURE: they read, call the model, return — the writes happen in review/finish.
    builder.add_node(
        "assess_fit",
        assess_fit,
        cache_policy=CachePolicy(key_func=fit_cache_key, ttl=ttl),
        retry_policy=llm_retry,
        timeout=llm_timeout,
        error_handler=assess_failed,
    )
    builder.add_node("review", review)
    builder.add_node(
        "judge",
        judge,
        cache_policy=CachePolicy(key_func=judge_cache_key, ttl=ttl),
        retry_policy=llm_retry,
        timeout=llm_timeout,
        error_handler=judge_failed,
    )
    builder.add_node("finish", finish)

    builder.add_edge(START, "select_jobs")
    builder.add_conditional_edges("select_jobs", route_jd, ["fetch_jd", "apply_rules"])
    builder.add_edge("fetch_jd", "apply_rules")
    builder.add_conditional_edges("apply_rules", route_fit, ["assess_fit", "finish"])
    builder.add_edge("assess_fit", "review")
    builder.add_conditional_edges("review", route_judge, ["judge", "finish"])
    builder.add_edge("judge", "finish")
    builder.add_edge("finish", END)
    return builder


# Exported for `langgraph dev` / Studio and `jobhunt diagrams` (no cache backend).
graph = build().compile(name="triage")
