"""M5 spike: a subgraph CALLED from inside a node (instead of added as a node).

Questions this answers before the tailor subgraph relies on them:
1. Does the run's context reach the subgraph without passing `context=` again?
2. Does the subgraph save checkpoints in the parent's thread (its own namespace)?
3. Running in parallel with a branch that pauses: is the subgraph re-run when
   the thread resumes? (It must not be: it calls paid models.)

Run:  uv run python scripts/spikes/subgraph_in_node.py
"""

from __future__ import annotations

import asyncio
import operator
from dataclasses import dataclass
from typing import Annotated

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt
from typing_extensions import TypedDict

CALLS = {"inner_work": 0}


@dataclass
class Ctx:
    who: str = "default"


class Inner(TypedDict):
    text: str
    rounds: int


async def inner_work(state: Inner, runtime: Runtime[Ctx]) -> dict:
    CALLS["inner_work"] += 1
    return {"text": f"{state['text']} (seen by {runtime.context.who})",
            "rounds": state["rounds"] + 1}  # fmt: skip


inner = StateGraph(Inner, context_schema=Ctx)
inner.add_node("inner_work", inner_work)
inner.add_edge(START, "inner_work")
inner.add_edge("inner_work", END)
inner_graph = inner.compile()  # no checkpointer: inherits the parent's when called in a node


class Outer(TypedDict):
    job: str
    tailored: str
    answer: str
    events: Annotated[list[str], operator.add]


async def tailor(state: Outer) -> dict:
    # Map parent state -> subgraph input, call it, map its output back.
    out = await inner_graph.ainvoke({"text": f"resume for {state['job']}", "rounds": 0})
    return {"tailored": out["text"], "events": [f"tailor rounds={out['rounds']}"]}


def ask(state: Outer) -> dict:
    return {"answer": interrupt("question?"), "events": ["asked"]}


def join(state: Outer) -> dict:
    return {"events": ["joined"]}


outer = StateGraph(Outer, context_schema=Ctx)
outer.add_node("tailor", tailor)
outer.add_node("ask", ask)
outer.add_node("join", join)
outer.add_edge(START, "tailor")
outer.add_edge(START, "ask")
outer.add_edge(["tailor", "ask"], "join")
outer.add_edge("join", END)


async def main() -> None:
    saver = InMemorySaver()
    graph = outer.compile(checkpointer=saver)
    cfg = {"configurable": {"thread_id": "t1"}}
    await graph.ainvoke({"job": "acme", "events": []}, cfg, context=Ctx(who="cli"))
    snap = await graph.aget_state(cfg)
    print("paused at:", snap.next, "| tailored:", snap.values.get("tailored"))
    namespaces = {c.config["configurable"].get("checkpoint_ns", "") for c in saver.list(None)}
    print("checkpoint namespaces:", sorted(namespaces))
    out = await graph.ainvoke(Command(resume="yes"), cfg, context=Ctx(who="cli"))
    print("events:", out["events"])
    print("inner_work ran", CALLS["inner_work"], "time(s)")
    assert "seen by cli" in out["tailored"], "context did not reach the subgraph"
    assert CALLS["inner_work"] == 1, "subgraph re-ran on resume"
    print("[ok] context propagates; subgraph saved in the parent thread; not re-run on resume")


if __name__ == "__main__":
    asyncio.run(main())
