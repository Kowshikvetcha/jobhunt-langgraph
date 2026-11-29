"""Spike (M2): CachePolicy on a node fanned out with Send, plus an error handler.

Questions:
  1. Is the cache key computed from each Send task's own payload?
  2. On a second run, is a cached task skipped (function not called) and its
     update still applied through the reducer?
  3. Is a task that RAISED (and was turned into data by the error handler)
     cached? It must not be: a "budget exhausted" result frozen in the cache
     would block that job until the entry expires.
  4. Does SqliteCache persist across separately compiled graphs (a new run)?

Run:  uv run python scripts/spikes/cache_policy_send.py

Findings (langgraph 1.2.24): 1 yes (key_func receives the payload),
2 yes, 3 NO - errors and handler results are not cached, 4 yes.
Windows note: SqliteCache has no close(); its file stays locked until the
object is garbage-collected.
"""

from __future__ import annotations

import asyncio
import operator
import tempfile
from collections import Counter
from pathlib import Path
from typing import Annotated

from langgraph.cache.sqlite import SqliteCache
from langgraph.errors import NodeError
from langgraph.graph import END, START, StateGraph
from langgraph.types import CachePolicy, Command, Send
from typing_extensions import TypedDict


class State(TypedDict):
    items: list[str]
    budget_ok: bool
    results: Annotated[list[dict], operator.add]


calls: Counter[str] = Counter()


class OverBudget(Exception):
    pass


async def assess(task: dict) -> dict:
    calls[task["item"]] += 1
    if not task["budget_ok"] and task["item"] == "b":
        raise OverBudget("daily cap reached")
    return {"results": [{"item": task["item"], "status": "assessed"}]}


def on_error(task: dict, error: NodeError) -> Command:
    return Command(
        update={"results": [{"item": task["item"], "status": type(error.error).__name__}]},
        goto="collect",
    )


def fan_out(state: State) -> list[Send]:
    return [
        Send("assess", {"item": i, "budget_ok": state["budget_ok"], "noise": id(state)})
        for i in state["items"]
    ]


def collect(state: State) -> dict:
    return {}


def build(cache_path: Path):
    builder = StateGraph(State)
    builder.add_node(
        "assess",
        assess,
        # the key ignores "noise": only what decides the answer goes in the key
        cache_policy=CachePolicy(key_func=lambda task: task["item"]),
        error_handler=on_error,
    )
    builder.add_node("collect", collect)
    builder.add_conditional_edges(START, fan_out, ["assess"])
    builder.add_edge("assess", "collect")
    builder.add_edge("collect", END)
    return builder.compile(cache=SqliteCache(path=str(cache_path)))


async def main() -> None:
    # SqliteCache has no close(): on Windows its file stays locked until the
    # object is garbage-collected, so ignore the temp-folder cleanup error.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / "cache.db"
        run1 = await build(path).ainvoke({"items": ["a", "b"], "budget_ok": False})
        print("run 1:", sorted((r["item"], r["status"]) for r in run1["results"]), dict(calls))
        # a NEW compiled graph on the same cache file = the next day's run
        run2 = await build(path).ainvoke({"items": ["a", "b"], "budget_ok": True})
        print("run 2:", sorted((r["item"], r["status"]) for r in run2["results"]), dict(calls))
        print("a called once (cached on run 2):", calls["a"] == 1)
        print("b called twice (failure was not cached):", calls["b"] == 2)


if __name__ == "__main__":
    asyncio.run(main())
