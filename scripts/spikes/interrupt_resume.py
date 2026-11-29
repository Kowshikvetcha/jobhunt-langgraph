"""Spike (M3): checkpointer + interrupt + resume, as the application graph will use them.

Each "process" below opens its own AsyncSqliteSaver connection and compiles its
own graph object, the way two separate CLI invocations would.

Questions:
  1. After an interrupt, what does ainvoke return, and what does aget_state show?
  2. Can a different process resume the thread with Command(resume=...)?
  3. Does the interrupted node re-run from its start on resume?
  4. With interrupt(..., response_schema=Model), what happens on an invalid resume?
  5. Do two parallel branches join with add_edge(["b", "c"], "d")?
  6. Is durability="sync" accepted; what does the history look like?
  7. Can we fork from an earlier checkpoint (time travel) and delete a thread?

Run:  uv run python scripts/spikes/interrupt_resume.py

Findings (langgraph 1.2.24, langgraph-checkpoint-sqlite 3.1.3):
  1. ainvoke returns the state plus "__interrupt__"; aget_state shows next=("ask",)
     and .interrupts[0] with the value and the response schema (JSON Schema).
  2. Yes: a new connection + a new compiled graph resumes the thread.
  3. Yes: "ask" ran 3 times (first pause, invalid resume, valid resume). Code
     before interrupt() must be safe to repeat.
  4. ainvoke raises pydantic.ValidationError; nothing is saved; still waiting.
  5. Yes: "d" ran once, after both "b" and "c".
  6. Yes; 6 checkpoints, newest first; config "metadata" (graph_version) is
     stored on every checkpoint.
  7. Re-running from the waiting checkpoint REPLAYS the recorded answer
     ("approve", although "reject" was sent). A real fork needs aupdate_state
     first, which creates a new checkpoint; resuming that takes the new answer.
     adelete_thread removes every checkpoint of the thread.
"""

from __future__ import annotations

import asyncio
import operator
import tempfile
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, ValidationError
from typing_extensions import TypedDict

runs: Counter[str] = Counter()


class Decision(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = ""


class State(TypedDict):
    job: str
    log: Annotated[list[str], operator.add]
    decision: str


def a(state: State) -> dict:
    runs["a"] += 1
    return {"log": ["a"]}


def b(state: State) -> dict:
    runs["b"] += 1
    return {"log": ["b"]}


def c(state: State) -> dict:
    runs["c"] += 1
    return {"log": ["c"]}


def d(state: State) -> dict:
    runs["d"] += 1
    return {"log": ["d (joined)"]}


def ask(state: State) -> dict:
    runs["ask"] += 1  # code BEFORE interrupt(): runs again on every resume
    answer: Decision = interrupt(
        {"question": f"apply to {state['job']}?"}, response_schema=Decision
    )
    return {"decision": answer.decision, "log": [f"ask -> {answer.decision}"]}


def build(saver):
    g = StateGraph(State)
    for name, fn in (("a", a), ("b", b), ("c", c), ("d", d), ("ask", ask)):
        g.add_node(name, fn)
    g.add_edge(START, "a")
    g.add_conditional_edges("a", lambda s: ["b", "c"], ["b", "c"])
    g.add_edge(["b", "c"], "d")  # waits for BOTH
    g.add_edge("d", "ask")
    g.add_edge("ask", END)
    return g.compile(checkpointer=saver)


async def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = str(Path(tmp) / "checkpoints.db")
        cfg = {"configurable": {"thread_id": "job:x:1"}, "metadata": {"graph_version": "spike-1"}}

        # --- process 1: start, run until the interrupt
        async with AsyncSqliteSaver.from_conn_string(db) as saver:
            out = await build(saver).ainvoke({"job": "x", "log": []}, cfg, durability="sync")
            print("1. ainvoke keys:", sorted(out))
            snap = await build(saver).aget_state(cfg)
            print("   next:", snap.next, "| interrupt value:", snap.interrupts[0].value)
            print("   response_schema surfaced:", bool(snap.interrupts[0].response_schema))
            print("5. joined log:", snap.values["log"])

        # --- process 2: invalid answer
        async with AsyncSqliteSaver.from_conn_string(db) as saver:
            try:
                await build(saver).ainvoke(Command(resume={"decision": "maybe"}), cfg)
                print("4. invalid resume accepted?!")
            except ValidationError as exc:
                print("4. invalid resume raised ValidationError:", exc.errors()[0]["type"])
            snap = await build(saver).aget_state(cfg)
            print("   still waiting:", snap.next, len(snap.interrupts), "interrupt(s)")

        # --- process 3: valid answer
        async with AsyncSqliteSaver.from_conn_string(db) as saver:
            out = await build(saver).ainvoke(Command(resume={"decision": "approve"}), cfg)
            print("2. resumed in another process ->", out["decision"])
            print("3. node runs:", dict(runs))
            history = [s async for s in build(saver).aget_state_history(cfg)]
            print("6. checkpoints:", len(history))
            for s in history:
                m = s.metadata or {}
                print(
                    f"   step {m.get('step'):>2} source={m.get('source'):<6} next={s.next} "
                    f"version={m.get('graph_version')}"
                )
            # time travel: re-run from the checkpoint that was waiting at "ask"
            waiting = next(s for s in history if s.next == ("ask",))
            replay = await build(saver).ainvoke(
                Command(resume={"decision": "reject"}), waiting.config
            )
            print(
                "7. replay from the waiting checkpoint with 'reject' ->",
                replay["decision"],
                "(the recorded answer is replayed)",
            )
            # a real fork: update_state creates a NEW checkpoint branching from it
            forked = await build(saver).aupdate_state(waiting.config, {"log": ["forked"]})
            fork = await build(saver).ainvoke(Command(resume={"decision": "reject"}), forked)
            print("   fork via aupdate_state, then 'reject' ->", fork["decision"])
            print("   latest state now:", (await build(saver).aget_state(cfg)).values["decision"])
            await saver.adelete_thread("job:x:1")
            after = await build(saver).aget_state(cfg)
            print("   after adelete_thread: values =", after.values, "next =", after.next)


if __name__ == "__main__":
    asyncio.run(main())
