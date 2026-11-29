"""Spike (M4): the Store (long-term memory with vector search) and an interrupt
inside a subgraph, as the answers subgraph will use them.

Questions:
  1. AsyncSqliteStore with an embedding index: does asearch() find a saved
     answer for a differently worded question, and what is the score?
  2. May a namespace label contain "." (model names like "text-embedding-3-small")?
  3. Does a node inside a subgraph see the parent's store (runtime.store)?
  4. A subgraph that fans out with Send, then interrupts ONCE after the fan-in:
     what does the PARENT thread's aget_state show?
  5. Can another process resume it with Command(resume=...) on the parent?
  6. With input/output schemas on the subgraph, which keys reach the parent?

Run:  uv run python scripts/spikes/store_subgraph.py

Findings (langgraph 1.2.24, langgraph-checkpoint-sqlite 3.1.3):
  1. Yes: "Are you authorized to work in India?" found the saved
     "Are you legally authorized to work in India?". GOTCHA found later (M4
     tests): the index config key for the SQLite store is "text_fields", not
     "fields"; the first version of this spike used "fields", which is ignored
     silently, so the store embedded the whole JSON value (score 0.861 then).
     With "text_fields" only the question is embedded.
  2. No: "Namespace labels cannot contain periods" -> model names must be
     sanitised ("text-embedding-3-small" is fine, "model.v2" is not).
  3. Yes: runtime.store inside the subgraph is the store given to the parent's compile().
  4. ainvoke returns "__interrupt__"; the parent's next is ("answers",) and its
     .interrupts carry the subgraph's payload; aget_state(cfg, subgraphs=True)
     exposes the subgraph's own state (next = ("ask_once",)).
  5. Yes: a new store + saver connection resumes via the PARENT's config.
  6. Only the output schema's keys ("answers") reach the parent; "found" does not.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import operator
import re
import tempfile
from pathlib import Path
from typing import Annotated

from langchain_core.embeddings import Embeddings
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.store.sqlite.aio import AsyncSqliteStore
from langgraph.types import Command, Send, interrupt
from typing_extensions import TypedDict

DIMS = 64


class BagOfWords(Embeddings):
    """Words hashed into a vector: shared words -> similar vectors (offline, no model)."""

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * DIMS
        for w in re.findall(r"[a-z0-9]+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % DIMS] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


NS = ("answers", "bag-of-words")


# ---- subgraph: one task per question, then ONE batched interrupt ----------
class SubIn(TypedDict):
    questions: list[str]


class SubOut(TypedDict):
    answers: dict[str, str]


class SubState(TypedDict):
    questions: list[str]
    found: Annotated[list[dict], operator.add]
    answers: dict[str, str]


async def lookup(task: dict, runtime: Runtime) -> dict:
    hits = await runtime.store.asearch(NS, query=task["q"], limit=1)
    best = hits[0] if hits else None
    if best and best.score >= 0.75:
        return {"found": [{"q": task["q"], "a": best.value["answer"], "score": best.score}]}
    return {"found": [{"q": task["q"], "a": None, "score": best.score if best else None}]}


def fan_out(state: SubState) -> list[Send]:
    return [Send("lookup", {"q": q}) for q in state["questions"]]


def ask_once(state: SubState) -> dict:
    missing = [f["q"] for f in state["found"] if f["a"] is None]
    answers = {f["q"]: f["a"] for f in state["found"] if f["a"] is not None}
    if missing:
        given = interrupt({"kind": "questions", "missing": missing})
        answers.update(given)
    return {"answers": answers}


sub = StateGraph(SubState, input_schema=SubIn, output_schema=SubOut)
sub.add_node("lookup", lookup)
sub.add_node("ask_once", ask_once)
sub.add_conditional_edges(START, fan_out, ["lookup"])
sub.add_edge("lookup", "ask_once")
sub.add_edge("ask_once", END)
subgraph = sub.compile()  # no checkpointer: it uses the parent's


# ---- parent ----------------------------------------------------------------
class Parent(TypedDict):
    questions: list[str]
    answers: dict[str, str]
    log: Annotated[list[str], operator.add]


def after(state: Parent) -> dict:
    return {"log": [f"parent got {len(state['answers'])} answers; keys: {sorted(state)}"]}


def build(saver, store):
    g = StateGraph(Parent)
    g.add_node("answers", subgraph)  # a compiled graph AS a node
    g.add_node("after", after)
    g.add_edge(START, "answers")
    g.add_edge("answers", "after")
    g.add_edge("after", END)
    return g.compile(checkpointer=saver, store=store)


async def main() -> None:
    # The SQLite store reads "text_fields"; with "fields" it silently embeds the
    # whole value (that is how this spike first scored 0.861, see Findings).
    index = {"dims": DIMS, "embed": BagOfWords(), "text_fields": ["question"]}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        ck, st = str(Path(tmp) / "ck.db"), str(Path(tmp) / "store.db")
        cfg = {"configurable": {"thread_id": "t1"}}

        async with AsyncSqliteStore.from_conn_string(st, index=index) as store:
            await store.setup()
            await store.aput(NS, "q1", {"question": "Are you legally authorized to work in India?",
                                        "answer": "Yes"})  # fmt: skip
            hits = await store.asearch(NS, query="Are you authorized to work in India?", limit=2)
            print("1. search:", [(h.key, round(h.score, 3)) for h in hits])
            try:
                await store.aput(("answers", "text-embedding-3-small"), "x", {"question": "q"})
                print("2. '.'-free label ok; trying a dotted one...")
                await store.aput(("answers", "model.v2"), "x", {"question": "q"})
                print("   dotted label accepted")
            except ValueError as exc:
                print("2. dotted label rejected:", exc)

            async with AsyncSqliteSaver.from_conn_string(ck) as saver:
                out = await build(saver, store).ainvoke(
                    {"questions": ["Are you authorized to work in India?",
                                   "What is your notice period?"], "log": []},
                    cfg,
                )  # fmt: skip
                print("3/4. parent returned keys:", sorted(out))
                snap = await build(saver, store).aget_state(cfg)
                print("   parent next:", snap.next, "| interrupts:",
                      [i.value for i in snap.interrupts])  # fmt: skip
                sub_snap = await build(saver, store).aget_state(cfg, subgraphs=True)
                task = sub_snap.tasks[0]
                print("   subgraph task:", task.name, "| subgraph next:",
                      task.state.next if task.state else None)  # fmt: skip

        # "another process": new store + saver connections
        async with (
            AsyncSqliteStore.from_conn_string(st, index=index) as store,
            AsyncSqliteSaver.from_conn_string(ck) as saver,
        ):
            out = await build(saver, store).ainvoke(
                Command(resume={"What is your notice period?": "30 days"}), cfg
            )
            print("5. resumed:", out["answers"])
            print("6.", out["log"][-1])


if __name__ == "__main__":
    asyncio.run(main())
