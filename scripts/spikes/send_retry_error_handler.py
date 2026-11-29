"""Spike (M1): how Send fan-out, RetryPolicy, TimeoutPolicy and error_handler interact.

Questions:
  1. Does a failing Send task stop its siblings, or the run?
  2. Is the error handler called once, after the retries are used up?
  3. Does the handler receive the failed task's own Send payload?
  4. Is a node timeout retried, and then handled like any other error?
  5. Is an exception NOT listed in retry_on handed to the handler without a retry?
  6. If every task fails, does the node after the fan-out still run?
  7. With the handler returning Command(goto=...), does that node run exactly once?

Findings (langgraph 1.2.24): 1 no, 2 yes, 3 yes, 4 only if NodeTimeoutError is
in retry_on (an explicit retry_on replaces the default, which retries it),
5 yes, 6 NO unless the handler routes there itself, 7 yes.

Run:  uv run python scripts/spikes/send_retry_error_handler.py
"""

from __future__ import annotations

import asyncio
import operator
from collections import Counter
from typing import Annotated

from langgraph.errors import NodeError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, Send
from typing_extensions import TypedDict


class Transient(Exception):
    pass


class State(TypedDict):
    items: list[str]
    results: Annotated[list[dict], operator.add]


calls: Counter[str] = Counter()


async def work(arg: dict) -> dict:
    item = arg["item"]
    calls[item] += 1
    if item == "flaky" and calls[item] == 1:
        raise Transient("first call fails")
    if item == "down":
        raise Transient("always fails")
    if item == "bug":
        raise KeyError("parser bug")
    if item == "hang":
        await asyncio.sleep(5)
    return {"results": [{"item": item, "status": "ok", "calls": calls[item]}]}


def on_error(arg: dict, error: NodeError) -> Command:
    item = arg["item"]
    # 7. The handler runs as its own node ("__error_handler__work") with NO
    # outgoing edges: without goto, an all-failed fan-out never reaches collect.
    return Command(
        update={
            "results": [
                {
                    "item": item,
                    "status": "error",
                    "calls": calls[item],
                    "error": f"{type(error.error).__name__}: {error.error}",
                }
            ]
        },
        goto="collect",
    )


def fan_out(state: State) -> list[Send]:
    return [Send("work", {"item": i}) for i in state["items"]]


def collect(state: State) -> dict:
    return {"results": [{"item": "collect", "status": "ran", "calls": 0}]}


builder = StateGraph(State)
builder.add_node(
    "work",
    work,
    retry_policy=RetryPolicy(
        max_attempts=2, initial_interval=0.05, jitter=False, retry_on=(Transient,)
    ),
    timeout=0.3,
    error_handler=on_error,
)
builder.add_node("collect", collect)
builder.add_conditional_edges(START, fan_out, ["work"])
builder.add_edge("work", "collect")
builder.add_edge("collect", END)
graph = builder.compile()


async def main() -> None:
    out = await graph.ainvoke({"items": ["ok", "flaky", "down", "bug", "hang"]})
    for r in sorted(out["results"], key=lambda r: r["item"]):
        print(r)
    print("collect ran", sum(r["item"] == "collect" for r in out["results"]), "time(s)")
    # 6. If EVERY task fails, does the next node (collect) still run?
    print("--- all tasks fail; streamed updates:")
    async for chunk in graph.astream({"items": ["down", "bug"]}, stream_mode="updates"):
        print(chunk)


if __name__ == "__main__":
    asyncio.run(main())
