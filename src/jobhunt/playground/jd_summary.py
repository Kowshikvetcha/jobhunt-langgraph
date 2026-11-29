"""M0 learning graph: summarize a job description, with a judge that can send it back.

    START -> clean -> summarize -> judge --(grounded or out of tries)--> END
                         ^           |
                         +-----------+  (not grounded: retry with the judge's feedback)

It is tiny on purpose, but it already uses most of the Graph API:
state schema, nodes, normal edges, a conditional edge, a loop with a counter,
runtime context, two model roles (fast writer + judge), structured output and
the daily budget. Chapter: docs/learn/01-langgraph-mental-model.md.
Run it:  uv run jobhunt hello            (needs OPENAI_API_KEY in .env)
Studio:  uv run langgraph dev            (graph "jd_summary")
"""

from __future__ import annotations

import re
from typing import Literal, NotRequired

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from jobhunt.core.budget import BudgetExceeded
from jobhunt.core.context import AppContext, get_services

MAX_ATTEMPTS = 2
MAX_JD_CHARS = 12_000


# --------------------------------------------------------------------------
# Structured-output schemas (what we ask the models to return)
# --------------------------------------------------------------------------
# LEARN: `model.with_structured_output(JDSummary)` makes the model return a
# validated JDSummary instead of free text. The field descriptions are sent to
# the model as part of the schema — they are prompt text.
class JDSummary(BaseModel):
    """A structured summary of one job description."""

    title: str = Field(description="The job title as written in the posting")
    seniority: Literal["intern", "junior", "mid", "senior", "lead", "unknown"]
    must_have_skills: list[str] = Field(description="Skills the JD says are required")
    nice_to_have_skills: list[str] = Field(description="Skills the JD calls optional/bonus")
    years_required: int | None = Field(description="Minimum years of experience, if stated")
    work_mode: Literal["remote", "hybrid", "onsite", "unknown"]
    one_line: str = Field(description="One sentence: what this person would actually do")


class Grounding(BaseModel):
    """A judge's verdict on whether a summary is supported by the source text."""

    grounded: bool = Field(description="True only if every field is supported by the JD")
    unsupported: list[str] = Field(description="Fields or claims not supported by the JD")
    feedback: str = Field(description="Concrete instructions to fix the summary, or ''")


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------
# LEARN: the state schema is the graph's shared memory. Each node receives the
# current state and returns a *partial update* (a dict with some keys). Keys
# without a reducer are simply overwritten by the update.
# We store plain dicts (model_dump()) rather than pydantic objects so the state
# stays JSON-serializable — that matters once a checkpointer saves it (M3).
class JDSummaryState(TypedDict):
    jd_text: str
    summary: NotRequired[dict | None]
    verdict: NotRequired[dict | None]
    attempts: NotRequired[int]
    error: NotRequired[str | None]


# --------------------------------------------------------------------------
# Nodes — plain (async) functions: state in, partial update out
# --------------------------------------------------------------------------
def clean(state: JDSummaryState) -> dict:
    """Deterministic node: no LLM. Normalise whitespace and cap the length."""
    text = re.sub(r"[ \t]+", " ", state["jd_text"])
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return {"jd_text": text[:MAX_JD_CHARS], "attempts": 0, "summary": None, "verdict": None}


async def summarize(state: JDSummaryState, runtime: Runtime[AppContext]) -> dict:
    """LLM node (role "fast"): write a structured summary, using judge feedback on retries."""
    services = await get_services(runtime)
    messages = [
        SystemMessage(
            "You summarize job descriptions. Use ONLY information stated in the text. "
            "If something is not stated, use 'unknown', null or an empty list."
        ),
        HumanMessage(f"Job description:\n\n{state['jd_text']}"),
    ]
    if (verdict := state.get("verdict")) and not verdict["grounded"]:
        messages.append(
            HumanMessage(
                "A reviewer rejected your previous summary:\n"
                f"{state['summary']}\n\nFeedback: {verdict['feedback']}\n"
                "Write a corrected summary."
            )
        )

    try:
        async with services.budget.atrack("fast"):  # raises BudgetExceeded at the cap
            model = (await services.models.achat("fast")).with_structured_output(JDSummary)
            summary: JDSummary = await model.ainvoke(messages)
    except BudgetExceeded as exc:
        # LEARN: an expected failure becomes *data in the state*, and routing
        # decides what happens next. Raising would fail the whole run.
        return {"error": str(exc), "attempts": state.get("attempts", 0) + 1}

    return {"summary": summary.model_dump(), "attempts": state.get("attempts", 0) + 1}


async def judge(state: JDSummaryState, runtime: Runtime[AppContext]) -> dict:
    """LLM-as-judge node (role "judge"): is every field supported by the JD?"""
    if state.get("error") or not state.get("summary"):
        return {}
    services = await get_services(runtime)
    # LEARN: a judge must grade against the SAME contract the writer was given.
    # The first live run failed because the writer was told "use 'unknown' when
    # not stated" and the judge wasn't — so it rejected correct summaries.
    messages = [
        SystemMessage(
            "You are a strict reviewer. Compare a structured summary to its source job "
            "description. A field is unsupported if it asserts something the source does "
            "not state. The writer was instructed to use 'unknown', null or an empty list "
            "when the source does not state something: those values are CORRECT in that "
            "case, not unsupported."
        ),
        HumanMessage(f"SOURCE:\n{state['jd_text']}\n\nSUMMARY:\n{state['summary']}"),
    ]
    try:
        async with services.budget.atrack("judge"):
            model = (await services.models.achat("judge")).with_structured_output(Grounding)
            verdict: Grounding = await model.ainvoke(messages)
    except BudgetExceeded as exc:
        return {"error": str(exc)}
    return {"verdict": verdict.model_dump()}


# --------------------------------------------------------------------------
# Routing — a conditional edge is a function: state in, next node name out
# --------------------------------------------------------------------------
# LEARN: the Literal return annotation tells LangGraph (and the diagram) which
# nodes this edge can lead to. END is the string "__end__".
def after_judge(state: JDSummaryState) -> Literal["summarize", "__end__"]:
    if state.get("error"):
        return END
    verdict = state.get("verdict") or {}
    if verdict.get("grounded") or state.get("attempts", 0) >= MAX_ATTEMPTS:
        return END
    return "summarize"


# --------------------------------------------------------------------------
# Wiring
# --------------------------------------------------------------------------
def build() -> StateGraph:
    """Return the *uncompiled* builder so callers choose how to compile it
    (with a checkpointer for real runs, without one for Studio / tests)."""
    builder = StateGraph(JDSummaryState, context_schema=AppContext)
    builder.add_node("clean", clean)
    builder.add_node("summarize", summarize)
    builder.add_node("judge", judge)
    builder.add_edge(START, "clean")
    builder.add_edge("clean", "summarize")
    builder.add_edge("summarize", "judge")
    builder.add_conditional_edges("judge", after_judge)
    return builder


# Exported for `langgraph dev` / Studio (see langgraph.json). Compiled WITHOUT a
# checkpointer: the dev server provides its own persistence.
graph = build().compile(name="jd_summary")
