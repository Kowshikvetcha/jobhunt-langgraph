"""The answers subgraph: every question of one application form answered, or
asked of you in ONE pause.

```mermaid
flowchart LR
    S((START)) --> collect_questions
    collect_questions -- "Send x N questions" --> resolve
    collect_questions -. "no questions" .-> ask_you
    resolve --> ask_you{{"ask_you (one pause)"}}
    ask_you --> save --> E((END))
```

Used as a NODE of the application graph (apply/graph.py). It has no
checkpointer of its own: compiled inside a checkpointed parent, it is saved
in the parent's thread, and its pause pauses the parent (chapter 10).
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from jobhunt.answers.nodes import (
    ask_you,
    collect_questions,
    resolve_question,
    route_questions,
    save,
)
from jobhunt.answers.state import AnswersInput, AnswersOutput, AnswersState
from jobhunt.core.context import AppContext


def build() -> StateGraph:
    builder = StateGraph(
        AnswersState,
        context_schema=AppContext,
        input_schema=AnswersInput,
        output_schema=AnswersOutput,
    )
    builder.add_node("collect_questions", collect_questions)
    builder.add_node("resolve", resolve_question)
    builder.add_node("ask_you", ask_you)
    builder.add_node("save", save)
    builder.add_edge(START, "collect_questions")
    builder.add_conditional_edges("collect_questions", route_questions, ["resolve", "ask_you"])
    builder.add_edge("resolve", "ask_you")
    builder.add_edge("ask_you", "save")
    builder.add_edge("save", END)
    return builder


# For Studio and diagrams; the application graph compiles its own copy.
graph = build().compile(name="answers")
