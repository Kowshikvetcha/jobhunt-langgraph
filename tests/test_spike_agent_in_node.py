"""M0 spike: can a `create_agent` agent run inside a node of a checkpointed graph
WITHOUT writing its (large, page-content-filled) message history into the
parent thread's checkpoints?

Why it matters: the M6 form agent reads web pages. If it inherited the parent's
checkpointer, every tool call's page dump would be saved in state/checkpoints.db
and, after a crash, the agent could resume half-way against a reloaded page.

LEARN: a compiled graph used inside another graph's node is a *subgraph*. Its
`checkpointer` argument decides persistence:
  None  (default) -> inherits the parent's checkpointer (writes under a child namespace)
  False           -> stateless: no checkpoints, no interrupts
Docs: https://docs.langchain.com/oss/python/langgraph/use-subgraphs
"""

from __future__ import annotations

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph
from typing_extensions import TypedDict

from tests.fakes import fake_model, tool_call


@tool
def lookup_answer_key(label: str) -> str:
    """Return the approved answer key for a form field label."""
    return {"Email": "contact.email"}.get(label, "unknown")


class S(TypedDict, total=False):
    result: str


def build_parent(agent_checkpointer):
    async def prepare(state: S) -> S:
        model = fake_model(
            tool_call("lookup_answer_key", label="Email"), AIMessage("Email -> contact.email")
        )
        agent = create_agent(model, tools=[lookup_answer_key], checkpointer=agent_checkpointer)
        out = await agent.ainvoke({"messages": [HumanMessage("Map the Email field.")]})
        return {"result": out["messages"][-1].content}

    builder = StateGraph(S)
    builder.add_node("prepare", prepare)
    builder.add_edge(START, "prepare")
    saver = InMemorySaver()
    return builder.compile(checkpointer=saver), saver


def namespaces(saver: InMemorySaver) -> set[str]:
    return {c.config["configurable"]["checkpoint_ns"] for c in saver.list(None)}


async def test_agent_with_checkpointer_false_leaves_no_trace_in_parent_thread():
    graph, saver = build_parent(agent_checkpointer=False)
    out = await graph.ainvoke({}, {"configurable": {"thread_id": "t1"}})
    assert out["result"] == "Email -> contact.email"  # the tool loop really ran
    assert namespaces(saver) == {""}  # only the parent's own checkpoints


async def test_default_agent_inherits_parent_checkpointer():
    graph, saver = build_parent(agent_checkpointer=None)
    await graph.ainvoke({}, {"configurable": {"thread_id": "t1"}})
    child = [ns for ns in namespaces(saver) if ns]
    assert child and child[0].startswith("prepare:")  # agent steps saved under the node
