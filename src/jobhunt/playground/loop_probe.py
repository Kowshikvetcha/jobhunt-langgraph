"""Diagnostic graph: reports which asyncio event loop a node runs on.

Why it exists: on Windows, async Playwright can only start a browser on the
Proactor event loop. Run this graph under each host we use (CLI, web console,
`langgraph dev`) to see which loop it gets. Chapter: docs/learn/02-tooling.md.
"""

from __future__ import annotations

import asyncio
import sys

from langgraph.graph import START, StateGraph
from typing_extensions import TypedDict


class ProbeState(TypedDict, total=False):
    loop: str
    platform: str
    python: str


async def probe(state: ProbeState) -> ProbeState:
    return {
        "loop": type(asyncio.get_running_loop()).__name__,
        "platform": sys.platform,
        "python": sys.version.split()[0],
    }


builder = StateGraph(ProbeState)
builder.add_node("probe", probe)
builder.add_edge(START, "probe")
graph = builder.compile(name="loop_probe")
