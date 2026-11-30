"""The runtime context every jobhunt graph declares as its `context_schema`.

LEARN: `StateGraph(State, context_schema=AppContext)` lets a node declare a
`runtime: Runtime[AppContext]` parameter and read `runtime.context`. Callers
pass it per run: `graph.ainvoke(inputs, context=AppContext(mode="dry_run"))`.
Context is not saved in checkpoints — which is why anything that must survive a
pause/resume (like whether a thread may really submit) goes in *state* instead
(docs: https://docs.langchain.com/oss/python/concepts/context).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Literal

from langgraph.runtime import Runtime

from jobhunt.core.http import HttpClient
from jobhunt.core.services import Services, adefault_services


@dataclass
class AppContext:
    # "dry_run": never performs irreversible actions (submits). Default everywhere.
    mode: Literal["dry_run", "live"] = "dry_run"
    # True only for a run YOU started to submit (`approve --submit`, `continue
    # --submit`). The daily runner never sets it (ADR-030).
    allow_submit: bool = False
    # Injected dependencies; typed Any so LangGraph Studio can render the schema.
    services: Any = field(default=None, repr=False)
    # core.http.HttpClient for this run (the CLI opens and closes it).
    http: Any = field(default=None, repr=False)


async def get_services(runtime: Runtime[AppContext] | None) -> Services:
    """Services from the run's context, or the config-built defaults (CLI, Studio)."""
    ctx = runtime.context if runtime is not None else None
    if ctx is not None and getattr(ctx, "services", None) is not None:
        return ctx.services
    return await adefault_services()


_studio_http: HttpClient | None = None


async def get_http(runtime: Runtime[AppContext] | None) -> HttpClient:
    """The run's HTTP client. Studio runs pass no context, so they share one
    client for the life of the `langgraph dev` process."""
    global _studio_http
    ctx = runtime.context if runtime is not None else None
    if ctx is not None and getattr(ctx, "http", None) is not None:
        return ctx.http
    if _studio_http is None:
        services = await get_services(runtime)
        _studio_http = await asyncio.to_thread(HttpClient.from_settings, services.settings)
    return _studio_http
