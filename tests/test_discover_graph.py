"""The discover graph end to end, on a fake network.

What these tests pin down (docs/learn/03-parallelism.md, 04-reliability.md):
* fan-out: every source becomes one parallel task; the reducer merges results
* one failing source never fails the run, and never looks like "no jobs"
* transient failures are retried; bugs are not; timeouts are retried, then recorded
* even if EVERY source fails, the run still reaches collect and finish
* round 1 probes boards linked from new job descriptions
* a second run is idempotent: same postings, zero new
"""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
from langgraph.errors import NodeTimeoutError
from langgraph.types import RetryPolicy

from jobhunt.core.context import AppContext
from jobhunt.core.http import TransientHTTPError
from jobhunt.discover.graph import build
from jobhunt.discover.registry import BoardsFileError, interleave
from tests.http_fakes import Routes, Seq, fake_http

GH_ACME = "https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true"
LEVER_GONE = "https://api.lever.co/v0/postings/gone?mode=json"
ASHBY_FLAKY = "https://api.ashbyhq.com/posting-api/job-board/flaky?includeCompensation=true"
WORKABLE_BROKEN = "https://apply.workable.com/api/v1/widget/accounts/broken?details=true"
REMOTIVE = "https://remotive.com/api/remote-jobs?limit=200"
LEVER_NEWCO = "https://api.lever.co/v0/postings/newco?mode=json"

FAST_RETRY = RetryPolicy(
    max_attempts=2,
    initial_interval=0.01,
    jitter=False,
    retry_on=(TransientHTTPError, NodeTimeoutError),
)


def gh_jobs(*ids: int) -> dict:
    return {"jobs": [{"id": i, "title": f"Role {i}", "content": "<p>Python</p>"} for i in ids]}


def network() -> Routes:
    return Routes(
        {
            GH_ACME: gh_jobs(1, 2),
            LEVER_GONE: 404,
            ASHBY_FLAKY: Seq([503, {"jobs": [{"id": "x1", "title": "AI Eng"}]}]),
            WORKABLE_BROKEN: ["not", "an", "object"],  # wrong payload shape
            REMOTIVE: {
                "jobs": [
                    {
                        "id": 1,
                        "title": "Data Engineer",
                        "description": "<p>Apply at https://jobs.lever.co/newco</p>",
                    }
                ]
            },
            LEVER_NEWCO: [{"id": "11111111-2222-3333-4444-555555555555", "text": "ML Eng"}],
        }
    )


@pytest.fixture
def setup(home, make_services):
    (home / "data" / "boards.json").write_text(
        json.dumps(
            {
                "_comment": "test boards",
                "greenhouse": ["acme"],
                "lever": ["gone"],
                "ashby": ["flaky"],
                "workable": ["broken"],
            }
        ),
        encoding="utf-8",
    )
    services = make_services()
    services.settings.discover.feeds = ["remotive"]
    return services


async def run(services, routes, *, node_timeout=5.0, **inputs):
    graph = build(retry=FAST_RETRY, timeout=node_timeout).compile()
    async with fake_http(routes) as http:
        return await graph.ainvoke(inputs, context=AppContext(services=services, http=http))


async def test_full_run_records_every_outcome(setup):
    routes = network()
    out = await run(setup, routes)
    s = out["summary"]
    assert set(out) == {"run_id", "summary"}  # output_schema hides internal state
    assert (s["sources"], s["ok"], s["not_found"], s["error"]) == (5, 3, 1, 1)
    # acme 2 + flaky 1 + remotive 1 + probed newco 1
    assert (s["jobs_seen"], s["jobs_new"]) == (5, 5)
    assert s["probed"] == 1 and s["discovered"] == ["lever:newco"]
    assert s["errors"][0]["source"] == "workable:broken"
    assert "SourceError" in s["errors"][0]["error"]

    # transient 503 was retried once; the 404 and the bug were not retried
    assert routes.calls[ASHBY_FLAKY] == 2
    assert routes.calls[LEVER_GONE] == 1 and routes.calls[WORKABLE_BROKEN] == 1

    runs = {r["source_id"]: r for r in setup.jobs.source_runs(out["run_id"])}
    assert runs["lever:gone"]["status"] == "not_found"
    assert runs["lever:newco"]["round"] == 1
    boards = {b["token"]: b for b in setup.jobs.boards_overview()}
    assert boards["newco"]["origin"] == "discovered" and boards["newco"]["status"] == "active"
    assert boards["gone"]["fail_streak"] == 1


async def test_second_run_is_idempotent(setup):
    await run(setup, network())
    again = await run(setup, network())
    # newco is now a known board: swept in round 0, nothing left to probe
    assert again["summary"]["sources"] == 6 and again["summary"]["probed"] == 0
    assert again["summary"]["jobs_new"] == 0
    assert setup.jobs.count_jobs() == 5


async def test_every_source_failing_still_finishes(setup):
    down = httpx.ConnectError("network is down")
    routes = Routes({url: down for url in network().table})
    out = await run(setup, routes)
    s = out["summary"]
    assert s["error"] == s["sources"] == 5 and s["jobs_seen"] == 0
    assert all("TransientHTTPError" in e["error"] for e in s["errors"])
    assert routes.calls[GH_ACME] == 2  # retried once, then recorded
    assert len(setup.jobs.source_runs(out["run_id"])) == 5  # collect ran


async def test_hanging_source_times_out_is_retried_then_recorded(setup, monkeypatch):
    from jobhunt.discover.sources import boards

    calls = {"n": 0}

    async def hang(http, token, opts):
        calls["n"] += 1
        await asyncio.sleep(5)

    monkeypatch.setitem(boards.BOARD_FETCHERS, "greenhouse", hang)
    out = await run(setup, network(), node_timeout=0.2, only=["greenhouse:acme"], discovery=False)
    assert calls["n"] == 2
    assert "NodeTimeoutError" in out["summary"]["errors"][0]["error"]


async def test_only_and_no_feeds(setup):
    out = await run(setup, network(), only=["greenhouse:acme"], include_feeds=False)
    assert out["summary"]["sources"] == 1 and out["summary"]["jobs_seen"] == 2


async def test_no_sources_goes_straight_to_finish(setup):
    out = await run(setup, network(), only=["greenhouse:nothing-like-this"])
    assert out["summary"]["sources"] == 0


async def test_bad_boards_file_is_reported(setup, home):
    (home / "data" / "boards.json").write_text('{"greenhose": ["acme"]}', encoding="utf-8")
    with pytest.raises(BoardsFileError, match="unknown ATS 'greenhose'"):
        await run(setup, network())


def test_interleave_spreads_hosts():
    def src(name: str, i: int) -> dict:
        return {"id": f"{name}:{i}", "name": name}

    order = interleave([src("gh", 1), src("gh", 2), src("gh", 3), src("lv", 1), src("feed", 1)])
    assert [s["id"] for s in order] == ["gh:1", "lv:1", "feed:1", "gh:2", "gh:3"]


def test_studio_graph_compiles_with_handler_and_policies():
    from jobhunt.discover.graph import graph

    nodes = set(graph.get_graph().nodes)
    assert {"plan_sources", "fetch_source", "collect", "finish"} <= nodes
