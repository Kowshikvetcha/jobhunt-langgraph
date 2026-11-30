"""Nodes and routing of the discover graph (wiring: graph.py).

    START -> plan_sources --dispatch--> fetch_source x N --> collect --dispatch--> finish -> END
                              |          ^  (Send, parallel)   ^       |
                              |          +---------------------|-------+  round 1: probe new boards
                              +--------> scan_site (Naukri) ---+          (in the same super-step)

Every node is async and keeps blocking work (SQLite, file reads) off the event
loop with `asyncio.to_thread` (ADR-005).
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections import Counter
from typing import Any, Literal

from langgraph.errors import NodeError
from langgraph.runtime import Runtime
from langgraph.types import Command, Send

from jobhunt.core.context import AppContext, get_http, get_services
from jobhunt.discover import registry
from jobhunt.discover.sources import (
    BOARD_FETCHERS,
    FEED_FETCHERS,
    BoardNotFound,
    SourceOptions,
    naukri,
)
from jobhunt.discover.state import DiscoverState, FetchTask, SourceResult

# Show at most this many failures in the run summary (all are in source_runs).
SUMMARY_MAX_ERRORS = 20


def new_run_id() -> str:
    # Sortable and unique: "20261129T183005-1a2b3c"
    return time.strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]


def _result(
    task: FetchTask,
    status: str,
    *,
    seen: int = 0,
    new: int = 0,
    error: str | None = None,
    started: float | None = None,
) -> SourceResult:
    src = task["source"]
    return {
        "source_id": src["id"],
        "kind": src["kind"],
        "name": src["name"],
        "token": src.get("token", ""),
        "origin": src["origin"],
        "found_in": src.get("found_in"),
        "round": task["round"],
        "status": status,  # type: ignore[typeddict-item]
        "jobs_seen": seen,
        "jobs_new": new,
        "error": error,
        "duration_ms": None if started is None else int((time.perf_counter() - started) * 1000),
    }


# --------------------------------------------------------------------------
# plan_sources: decide what to fetch
# --------------------------------------------------------------------------
async def plan_sources(state: DiscoverState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    settings = services.settings
    run_id = new_run_id()
    sources = await asyncio.to_thread(
        registry.plan,
        services.jobs,
        settings.paths.boards_file,
        settings.discover.feeds,
        include_feeds=state.get("include_feeds", True),
        sites=["naukri"] if settings.naukri.enabled and state.get("include_sites", True) else [],
        only=state.get("only"),
    )
    await asyncio.to_thread(services.jobs.start_run, run_id)
    return {"run_id": run_id, "round": 0, "sources": sources, "candidates": []}


# --------------------------------------------------------------------------
# dispatch: the fan-out (a conditional edge that returns Sends)
# --------------------------------------------------------------------------
# LEARN: a conditional edge may return a node name OR a list of `Send`s.
# Each Send("fetch_source", payload) starts one task of that node with its own
# private input; all of them run in the same super-step, in parallel (up to
# the run's `max_concurrency`). This is LangGraph's map step.
# The same function routes from two places: after plan_sources (round 0, the
# known sources) and after collect (round 1, probes of newly found boards).
def dispatch(state: DiscoverState) -> list[Send] | Literal["finish"]:
    round_no = state.get("round", 0)
    todo = state.get("sources", []) if round_no == 0 else state.get("candidates", [])
    if not todo:
        return "finish"
    run_id = state["run_id"]
    # LEARN: one fan-out may target DIFFERENT nodes. A site read in the browser
    # (Naukri) goes to scan_site, which has its own timeout and retry policy;
    # all tasks still run in the same super-step, and collect waits for them all.
    return [
        Send("scan_site" if s["kind"] == "site" else "fetch_source",
             FetchTask(source=s, run_id=run_id, round=round_no))
        for s in todo
    ]  # fmt: skip


# --------------------------------------------------------------------------
# fetch_source: ONE board or feed (runs N times in parallel)
# --------------------------------------------------------------------------
# LEARN: this node's input is its FetchTask (the Send payload), not the graph
# state. It returns {"results": [one record]}; the `results` reducer merges
# the records of all parallel tasks.
# Failure handling is split three ways (docs/learn/04-reliability.md):
#   * expected outcome (404)            -> caught here, returned as data
#   * transient (429/5xx/timeout)       -> raised; RetryPolicy retries it
#   * anything else / retries exhausted -> raised; fetch_failed records it
async def fetch_source(task: FetchTask, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    http = await get_http(runtime)
    opts = SourceOptions(large_board_country=services.settings.discover.large_board_country)
    src = task["source"]
    started = time.perf_counter()
    try:
        if src["kind"] == "board":
            postings = await BOARD_FETCHERS[src["name"]](http, src["token"], opts)
        else:
            postings = await FEED_FETCHERS[src["name"]](http, opts)
    except BoardNotFound as exc:
        return {"results": [_result(task, "not_found", error=str(exc), started=started)]}

    # Persist here, in the map step: the postings never enter graph state.
    # The upsert is idempotent, so a retried task cannot duplicate jobs.
    seen, new = await asyncio.to_thread(services.jobs.upsert_postings, postings, task["run_id"])
    status = "ok" if seen else "empty"
    return {"results": [_result(task, status, seen=seen, new=new, started=started)]}


# --------------------------------------------------------------------------
# scan_site: Naukri, read in your logged-in automation Chrome (M7, ADR-035)
# --------------------------------------------------------------------------
# LEARN: a LONG node. A scan reads up to a dozen search pages and opens dozens
# of postings, with human-paced pauses: 10-30 minutes. A fixed run_timeout
# short enough to catch a hung page would also kill a healthy long scan, so
# the node (graph.py) has an IDLE timeout with refresh_on="heartbeat": every
# page that loads calls runtime.heartbeat(); a page that never loads stops
# the beats, and the node is cancelled after scan_idle_seconds. Progress lines
# go out through runtime.stream_writer (stream_mode="custom"; the CLI prints them).
async def scan_site(task: FetchTask, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    cfg = services.settings.naukri
    started = time.perf_counter()
    if services.browser is None:
        return {"results": [_result(task, "error", error="no browser configured",
                                    started=started)]}  # fmt: skip
    jobs, run_id = services.jobs, task["run_id"]

    async def lengths(ids: list[str]) -> dict[str, int]:
        return await asyncio.to_thread(jobs.text_lengths, ids)

    async def save(postings: list) -> tuple[int, int]:
        return await asyncio.to_thread(jobs.upsert_postings, postings, run_id)

    def progress(p: dict) -> None:
        runtime.stream_writer({"source": task["source"]["id"], **p})

    async with services.browser.page(attach=True) as page:
        runtime.heartbeat()  # the lock is ours and the page is open
        stats = await naukri.scan(page, cfg, lengths=lengths, save=save,
                                  beat=runtime.heartbeat, progress=progress)  # fmt: skip
    detail = (f"{stats.pages} page(s), {stats.cards} fresh card(s), {stats.stale} too old, "
              f"{stats.opened} posting(s) opened, {stats.closed} closed, "
              f"{stats.deferred} left for the next run")  # fmt: skip
    if stats.stopped:
        # An expected stop (login page, bot check, site down): the postings saved
        # so far are kept, and the source is marked so you see why.
        why = f"{stats.stopped} ({detail})"
        return {"results": [_result(task, "error", seen=stats.seen, new=stats.new, error=why,
                                    started=started)]}  # fmt: skip
    status = "ok" if stats.seen else "empty"
    return {"results": [_result(task, status, seen=stats.seen, new=stats.new, started=started)]}


# LEARN: a node-level ERROR HANDLER (add_node(..., error_handler=fetch_failed)).
# LangGraph calls it once a fetch_source task has failed for good (after its
# RetryPolicy gave up, or at once for errors the policy does not retry). It
# receives the failed task's own input plus a NodeError, and its update
# replaces the failed task's — so one broken board becomes one "error" record
# instead of failing the run.
# It runs as a separate hidden node ("__error_handler__fetch_source") with no
# edges of its own: without `goto="collect"`, a run in which EVERY fetch fails
# (no network) would stop here and never record anything.
async def fetch_failed(task: FetchTask, error: NodeError) -> Command:
    exc = error.error
    message = f"{type(exc).__name__}: {exc}"[:500]
    return Command(update={"results": [_result(task, "error", error=message)]}, goto="collect")


# --------------------------------------------------------------------------
# collect: the reduce step — runs once, after every task of the round
# --------------------------------------------------------------------------
async def collect(state: DiscoverState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    settings = services.settings.discover
    round_no = state["round"]
    results = [r for r in state.get("results", []) if r["round"] == round_no]
    await asyncio.to_thread(services.jobs.record_round, state["run_id"], round_no, results)

    candidates = []
    if round_no == 0 and state.get("discovery", True) and settings.max_probe > 0:
        candidates = await asyncio.to_thread(
            registry.find_candidates,
            services.jobs,
            state["run_id"],
            reject_retry_days=settings.reject_retry_days,
            limit=settings.max_probe,
        )
    # Next round: the probes (if any). dispatch() routes on this.
    return {"round": round_no + 1, "candidates": candidates}


# --------------------------------------------------------------------------
# finish: summary for the CLI and the discover_runs table
# --------------------------------------------------------------------------
async def finish(state: DiscoverState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    results = state.get("results", [])
    known = [r for r in results if r["round"] == 0]
    probes = [r for r in results if r["round"] == 1]
    counts = Counter(r["status"] for r in known)
    summary: dict[str, Any] = {
        "sources": len(known),
        **{s: counts.get(s, 0) for s in ("ok", "empty", "not_found", "error")},
        "jobs_seen": sum(r["jobs_seen"] for r in results),
        "jobs_new": sum(r["jobs_new"] for r in results),
        "probed": len(probes),
        "discovered": sorted(
            r["source_id"] for r in probes if r["status"] == "ok" and r["jobs_seen"] > 0
        ),
        "errors": [
            {"source": r["source_id"], "error": r["error"]}
            for r in results
            if r["status"] == "error"
        ][:SUMMARY_MAX_ERRORS],
    }
    await asyncio.to_thread(services.jobs.finish_run, state["run_id"], summary)
    return {"summary": summary}
