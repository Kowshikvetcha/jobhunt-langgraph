"""The application graph: one thread per job attempt, paused for your decisions.

```mermaid
flowchart LR
    S((START)) --> load_job
    load_job -- "qualified" --> tailor & answers
    load_job -- "anything else" --> review{{"review (pause)"}}
    review -- "approve" --> tailor & answers
    review -- "reject" --> record
    tailor --> prepare
    answers --> prepare
    prepare --> approve{{"approve (pause)"}}
    approve -- "approve" --> submit --> record
    approve -- "reject" --> record
    record --> E((END))
```

A checkpointer is REQUIRED (interrupts save the thread). The CLI compiles with
AsyncSqliteSaver on state/checkpoints.db (apply/driver.py); Studio supplies its own.
Chapters: docs/learn/07-checkpoints-threads.md, docs/learn/08-interrupts.md
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from jobhunt.apply.nodes import (
    answers,
    approve,
    load_job,
    prepare,
    record,
    review,
    route_after_approve,
    route_after_load,
    route_after_review,
    submit,
    tailor,
)
from jobhunt.apply.state import ApplicationInput, ApplicationState
from jobhunt.core.context import AppContext

# Stored on every checkpoint (run metadata) and on the applications row. Threads
# can wait for days; when nodes are renamed between milestones, this says which
# graph a paused thread was started with.
GRAPH_VERSION = "application-v1"


def build() -> StateGraph:
    builder = StateGraph(ApplicationState, context_schema=AppContext, input_schema=ApplicationInput)
    for name, fn in (
        ("load_job", load_job),
        ("review", review),
        ("tailor", tailor),
        ("answers", answers),
        ("prepare", prepare),
        ("approve", approve),
        ("submit", submit),
        ("record", record),
    ):
        builder.add_node(name, fn)

    builder.add_edge(START, "load_job")
    builder.add_conditional_edges("load_job", route_after_load, ["tailor", "answers", "review"])
    builder.add_conditional_edges("review", route_after_review, ["tailor", "answers", "record"])
    # LEARN: a JOIN. With a list of start nodes, "prepare" waits until BOTH
    # tailor and answers have finished (in M4/M5 they will take different times).
    builder.add_edge(["tailor", "answers"], "prepare")
    builder.add_edge("prepare", "approve")
    builder.add_conditional_edges("approve", route_after_approve, ["submit", "record"])
    builder.add_edge("submit", "record")
    builder.add_edge("record", END)
    return builder


# Exported for `langgraph dev` / Studio (which adds its own checkpointer) and diagrams.
graph = build().compile(name="application")
