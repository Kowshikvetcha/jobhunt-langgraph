"""The application graph: one thread per job attempt, paused for your decisions.

```mermaid
flowchart LR
    S((START)) --> load_job
    load_job -- "qualified" --> tailor & read_form
    load_job -- "anything else" --> review{{"review (pause)"}}
    review -- "approve" --> tailor & read_form
    review -- "reject" --> record
    read_form["read_form (other ATS: questions from the page; form agent if needed)"] --> answers
    tailor[["tailor (calls the tailor subgraph)"]] --> fill_form
    answers[["answers (subgraph; may pause for questions)"]] --> fill_form
    fill_form["fill_form (browser: fill + read back, never submit)"] --> prepare
    prepare --> approve{{"approve (pause)"}}
    prepare -. "no filler: you apply by hand" .-> handoff{{"handoff (pause)"}} --> record
    prepare -. "you gave up at the questions" .-> record
    approve -- "approve" --> submit
    submit -- "confirmed / refused / dry run" --> record
    submit -. "clicked, no confirmation" .-> check_sent{{"check_sent (pause)"}} --> record
    submit -. "form changed since approval" .-> fill_form
    submit -. "Naukri asked a new question" .-> answers_again[["answers_again (subgraph)"]]
    answers_again --> fill_form
    approve -- "reject" --> record
    record --> E((END))
```

A checkpointer is REQUIRED (interrupts save the thread), and the answers
subgraph needs a Store (the bank of your answers). The CLI compiles with
AsyncSqliteSaver + AsyncSqliteStore (apply/driver.py); Studio supplies its own.
Chapters: docs/learn/07-checkpoints-threads.md, 08-interrupts.md, 09-store-memory.md,
10-subgraphs.md, 13-side-effects.md (Naukri, M7), 14-agents.md
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from jobhunt.answers.graph import build as build_answers
from jobhunt.apply.nodes import (
    approve,
    fill_form,
    handoff,
    load_job,
    prepare,
    read_form,
    record,
    review,
    route_after_approve,
    route_after_load,
    route_after_prepare,
    route_after_review,
    tailor,
)
from jobhunt.apply.state import ApplicationInput, ApplicationState
from jobhunt.apply.submit import check_sent, route_after_submit, submit
from jobhunt.core.context import AppContext

# Stored on every checkpoint (run metadata) and on the applications row. Threads
# can wait for days; when nodes change between milestones, this says which
# graph a paused thread was started with. v2: the answers subgraph (M4);
# v3: the tailor subgraph (M5); v4: fill_form (M6a); v5: live submit (M6b);
# v6: read_form + the form agent, handoff (M6c); v7: Naukri, answers_again (M7).
GRAPH_VERSION = "application-v7"


def build() -> StateGraph:
    builder = StateGraph(ApplicationState, context_schema=AppContext, input_schema=ApplicationInput)
    builder.add_node("load_job", load_job)
    builder.add_node("review", review)
    builder.add_node("read_form", read_form)
    builder.add_node("tailor", tailor)
    # LEARN: a compiled graph added AS A NODE. It is compiled without a
    # checkpointer: inside a checkpointed parent it is saved in the parent's
    # thread, and an interrupt inside it pauses the parent (chapter 10).
    builder.add_node("answers", build_answers().compile())
    # LEARN: the SAME subgraph under a second name. When Naukri asks a new
    # question after Apply (M7), the thread must answer it and come back to
    # your approval. Routing back into "answers" would not work: its way out is
    # the JOIN with tailor, and a join fires once both have finished SINCE it
    # last fired — tailor will not run again, so fill_form would wait forever.
    # A second node with a plain edge to fill_form has no such wait.
    builder.add_node("answers_again", build_answers().compile())
    builder.add_node("fill_form", fill_form)
    builder.add_node("prepare", prepare)
    builder.add_node("approve", approve)
    builder.add_node("submit", submit)
    builder.add_node("check_sent", check_sent)
    builder.add_node("handoff", handoff)
    builder.add_node("record", record)

    builder.add_edge(START, "load_job")
    builder.add_conditional_edges("load_job", route_after_load,
                                  ["tailor", "read_form", "review"])  # fmt: skip
    builder.add_conditional_edges("review", route_after_review, ["tailor", "read_form", "record"])
    # The answers need the questions, which (for most ATS) come from the page.
    builder.add_edge("read_form", "answers")
    # LEARN: a JOIN. With a list of start nodes, "fill_form" waits until BOTH
    # tailor and answers have finished — answers may wait days for you. It does
    # not matter that answers starts a step later than tailor: the join counts
    # each source once, whenever it finishes.
    builder.add_edge(["tailor", "answers"], "fill_form")
    builder.add_edge("fill_form", "prepare")
    builder.add_conditional_edges("prepare", route_after_prepare, ["approve", "handoff", "record"])
    builder.add_edge("handoff", "record")
    builder.add_conditional_edges("approve", route_after_approve, ["submit", "record"])
    after_submit = ["check_sent", "fill_form", "answers_again", "record"]
    builder.add_conditional_edges("submit", route_after_submit, after_submit)
    builder.add_edge("answers_again", "fill_form")
    builder.add_edge("check_sent", "record")
    builder.add_edge("record", END)
    return builder


# Exported for `langgraph dev` / Studio (which adds its own checkpointer) and diagrams.
graph = build().compile(name="application")
