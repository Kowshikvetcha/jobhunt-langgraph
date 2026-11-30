"""The tailor subgraph: a résumé for one job, every claim checked against your master résumé.

```mermaid
flowchart LR
    S((START)) --> load_master
    load_master -- "LLM on" --> rewrite
    load_master -. "LLM off / no JD" .-> compose
    load_master -. "no master résumé" .-> E((END))
    rewrite -- "draft" --> check
    rewrite -. "budget / unreadable" .-> compose
    check -- "problems, rounds left" --> rewrite
    check -- "passes, or no rounds left" --> compose
    compose --> render --> E
```

The evaluator-optimizer pattern (docs/learn/11-workflow-patterns.md): `rewrite`
(role "smart") writes a draft whose bullets cite the master bullets they
state; `check` grades it — rules in code first, the judge LLM only if they pass
— and sends the findings back until the draft passes or `tailor.max_rounds` is
spent. `compose` reverts whatever still fails to your own wording; `render`
writes Markdown, HTML, a diff and the PDF.

The application thread CALLS this graph from its `tailor` node and maps state
in and out (apply/nodes.py); it is not added as a node (compare the answers
subgraph, chapter 10). It never pauses, so it needs no checkpointer of its
own: called inside a checkpointed node, it is saved in the parent's thread.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from jobhunt.core.context import AppContext
from jobhunt.tailor.nodes import (
    check,
    compose,
    load_master,
    render,
    rewrite,
    route_after_check,
    route_after_load,
    route_after_rewrite,
)
from jobhunt.tailor.state import TailorInput, TailorOutput, TailorState


def build() -> StateGraph:
    builder = StateGraph(
        TailorState,
        context_schema=AppContext,
        input_schema=TailorInput,
        output_schema=TailorOutput,
    )
    builder.add_node("load_master", load_master)
    builder.add_node("rewrite", rewrite)
    builder.add_node("check", check)
    builder.add_node("compose", compose)
    builder.add_node("render", render)
    builder.add_edge(START, "load_master")
    builder.add_conditional_edges("load_master", route_after_load, ["rewrite", "compose", END])
    builder.add_conditional_edges("rewrite", route_after_rewrite, ["check", "compose"])
    # LEARN: the cycle. check -> rewrite is an ordinary conditional edge that
    # points backwards; the round counter in state is what ends it.
    builder.add_conditional_edges("check", route_after_check, ["rewrite", "compose"])
    builder.add_edge("compose", "render")
    builder.add_edge("render", END)
    return builder


# One compiled instance: called by the application's tailor node, exported to
# Studio (`langgraph dev`) and drawn by `jobhunt diagrams`.
graph = build().compile(name="tailor")
