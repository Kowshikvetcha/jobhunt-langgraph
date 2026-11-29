"""Tests for the M0 learning graph — patterns reused by every later graph test.

LEARN (docs: https://docs.langchain.com/oss/python/langgraph/test):
  * test one node:   graph.nodes["clean"].invoke(state)
  * test the graph:  graph.ainvoke(inputs, context=AppContext(services=fakes))
  * fake the LLMs:   queue the exact replies each role should give
"""

from __future__ import annotations

from jobhunt.core.context import AppContext
from jobhunt.playground.jd_summary import Grounding, JDSummary, build, graph
from tests.fakes import fake_model, structured

SUMMARY = dict(
    title="ML Engineer",
    seniority="mid",
    must_have_skills=["python", "pytorch"],
    nice_to_have_skills=["langgraph"],
    years_required=3,
    work_mode="remote",
    one_line="Builds NLP systems.",
)


def test_clean_node_alone():
    out = graph.nodes["clean"].invoke({"jd_text": "a  \t b\n\n\n\nc"})
    assert out["jd_text"] == "a b\n\nc"
    assert out["attempts"] == 0


async def test_happy_path_judge_accepts_first_summary(make_services):
    services = make_services(
        fast=fake_model(structured(JDSummary, **SUMMARY)),
        judge=fake_model(structured(Grounding, grounded=True, unsupported=[], feedback="")),
    )
    result = await graph.ainvoke({"jd_text": "some JD"}, context=AppContext(services=services))
    assert result["summary"]["title"] == "ML Engineer"
    assert result["verdict"]["grounded"] is True
    assert result["attempts"] == 1


async def test_judge_rejection_loops_back_once(make_services):
    services = make_services(
        fast=fake_model(
            structured(JDSummary, **{**SUMMARY, "years_required": 10}),
            structured(JDSummary, **SUMMARY),
        ),
        judge=fake_model(
            structured(
                Grounding, grounded=False, unsupported=["years_required"], feedback="3 not 10"
            ),
            structured(Grounding, grounded=True, unsupported=[], feedback=""),
        ),
    )
    visited = []
    async for chunk in graph.astream(
        {"jd_text": "some JD"}, context=AppContext(services=services), stream_mode="updates"
    ):
        visited.extend(chunk)
    assert visited == ["clean", "summarize", "judge", "summarize", "judge"]


async def test_loop_stops_after_max_attempts(make_services):
    no = structured(Grounding, grounded=False, unsupported=["x"], feedback="fix x")
    services = make_services(
        fast=fake_model(structured(JDSummary, **SUMMARY), structured(JDSummary, **SUMMARY)),
        judge=fake_model(no, structured(Grounding, grounded=False, unsupported=["x"], feedback="")),
    )
    result = await graph.ainvoke({"jd_text": "JD"}, context=AppContext(services=services))
    assert result["attempts"] == 2
    assert result["verdict"]["grounded"] is False


async def test_budget_exhausted_becomes_state_not_exception(make_services):
    services = make_services(cap=0.0)  # nothing left today; models are never called
    result = await graph.ainvoke({"jd_text": "JD"}, context=AppContext(services=services))
    assert "budget" in result["error"]
    assert result.get("summary") is None


def test_graph_shape():
    drawn = build().compile().get_graph()
    assert set(drawn.nodes) == {"__start__", "clean", "summarize", "judge", "__end__"}
