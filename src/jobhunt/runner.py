"""The daily run, `jobhunt run` (M9, ADR-039): the graphs, in order, unattended.

    discover   boards, feeds, and Naukri in your Chrome (started if configured)
    triage     rules, LLM fit, judge
    continue   applications that stopped on an error, from their checkpoint
    apply      new application threads, best fit first, within [caps] per channel
    requests   decisions you queued in the console while a thread was busy
    track      replies from Gmail

Plain async Python that invokes each graph with its own run (and each
application with its own thread), NOT one big graph. Why (ADR-039):
* an application thread lives for days and pauses for you; an interrupt
  inside a subgraph would pause the whole daily run with it;
* each step has its own clock and its own failure: a step that fails or runs
  out of time is recorded, and the next one runs;
* the CLI, the console and this run call the same graphs the same way.

What it never does: submit. Threads it starts in "live" mode are still sent
only when YOU approve them with submit permission (ADR-030).

LEARN: the result is data, as in discover (chapter 04): state/run_status.json
records every step's outcome and what waits for you; a Windows notification
says the same in two lines.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import socket
import subprocess
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import urlparse

from jobhunt.core import notify
from jobhunt.core.applications import AlreadyOpen, Busy
from jobhunt.core.browser import FileLock
from jobhunt.core.context import AppContext
from jobhunt.core.http import HttpClient
from jobhunt.core.jobs import utc_now

HISTORY_KEEP = 60  # runs kept in state/run_history.jsonl


class RunnerBusy(RuntimeError):
    """Another `jobhunt run` holds state/runner.lock."""


@dataclass
class StepReport:
    name: str
    status: str = "ok"  # ok | skipped | failed | timeout
    seconds: float = 0.0
    detail: str = ""
    problems: list[str] = field(default_factory=list)


@dataclass
class RunContext:
    services: Any
    http: Any
    emit: Callable[[str], None]
    naukri_ok: bool = True  # the automation Chrome answered (or Naukri is off)


def _first(exc: BaseException) -> str:
    return f"{type(exc).__name__}: " + (str(exc).strip().splitlines() or [""])[0][:200]


# --------------------------------------------------------------------------
# the automation Chrome (Naukri)
# --------------------------------------------------------------------------
def cdp_up(cdp_url: str) -> bool:
    u = urlparse(cdp_url)
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((u.hostname or "127.0.0.1", u.port or 9222)) == 0


async def chrome_ready(settings: Any) -> tuple[bool, str]:
    """(ready, why not). Starts it with [runner] chrome_command if needed, as the
    old daily script did, and waits for its debugging port to answer."""
    url, cmd = settings.browser.cdp_url, settings.runner.chrome_command
    if await asyncio.to_thread(cdp_up, url):
        return True, ""
    if not cmd:
        return False, "the automation Chrome is not running ([runner] chrome_command is empty)"
    flags = 0
    if os.name == "nt":  # its own process: it keeps running after this run ends
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP

    def start() -> None:
        subprocess.Popen(cmd, creationflags=flags, stdin=subprocess.DEVNULL,  # noqa: S603
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip

    try:
        await asyncio.to_thread(start)
    except OSError as exc:
        return False, f"could not start the automation Chrome: {exc}"
    deadline = time.monotonic() + settings.runner.chrome_wait_seconds
    while time.monotonic() < deadline:
        if await asyncio.to_thread(cdp_up, url):
            return True, ""
        await asyncio.sleep(2)
    return False, f"the automation Chrome did not answer at {url}"


# --------------------------------------------------------------------------
# the steps
# --------------------------------------------------------------------------
async def step_discover(ctx: RunContext, report: StepReport) -> None:
    from jobhunt.discover.graph import build, site_timeout

    s = ctx.services.settings
    sites = True
    if s.naukri.enabled:
        ctx.naukri_ok, why = await chrome_ready(s)
        if not ctx.naukri_ok:
            sites = False
            report.problems.append(f"Naukri skipped: {why}")
    graph = build(site=site_timeout(s.naukri)).compile(name="discover")
    out = await graph.ainvoke({"include_sites": sites},
                              context=AppContext(services=ctx.services, http=ctx.http),
                              config={"max_concurrency": s.discover.max_concurrency})  # fmt: skip
    sm = out["summary"]
    report.detail = (f"{sm['sources']} sources, {sm['jobs_seen']} postings, "
                     f"{sm['jobs_new']} new; {sm['error']} source(s) failed")  # fmt: skip
    # A board that fails is health data (`jobhunt boards`); a site that needs
    # you (a login page, a bot check) is a problem.
    for e in sm["errors"]:
        if e["source"].startswith("site:"):
            report.problems.append(f"{e['source']}: {e['error'][:200]}")


async def step_triage(ctx: RunContext, report: StepReport) -> None:
    from langgraph.cache.sqlite import SqliteCache

    from jobhunt.triage.graph import build

    s = ctx.services.settings
    graph = build(cache_days=s.triage.llm.cache_days).compile(
        cache=SqliteCache(path=str(s.paths.llm_cache_db)), name="triage"
    )
    out = await graph.ainvoke({"limit": 0, "llm": True},
                              context=AppContext(services=ctx.services, http=ctx.http),
                              config={"max_concurrency": s.triage.llm.max_concurrency})  # fmt: skip
    sm = out["summary"]
    report.detail = (f"{sm['considered']} considered: {sm['qualified']} qualified, "
                     f"{sm['needs_me']} for you, {sm['pending']} pending; "
                     f"${sm['spent_usd']:.4f}")  # fmt: skip


async def step_continue(ctx: RunContext, report: StepReport) -> None:
    from jobhunt.apply import driver

    services = ctx.services
    stuck = await asyncio.to_thread(services.applications.stuck)
    if not stuck:
        report.detail = "nothing stopped on an error"
        return
    moved = 0
    async with driver.open_graph(services) as graph:
        for app in stuck:
            try:
                # Never with submit permission: a live submit that stopped
                # before its click waits for YOUR `continue --submit`.
                await driver.continue_(services, graph, app["id"], http=ctx.http)
                moved += 1
            except Busy:
                continue
            except Exception as exc:
                report.problems.append(f"#{app['id']} still stops: {_first(exc)}")
    report.detail = f"{moved} of {len(stuck)} continued"


async def step_apply(ctx: RunContext, report: StepReport) -> None:
    from jobhunt.apply import driver

    services = ctx.services
    s = services.settings
    naukri_on = s.naukri.enabled and ctx.naukri_ok
    caps = {"portal": s.caps.portal_per_day, "naukri": s.caps.naukri_per_day if naukri_on else 0}
    opened = await asyncio.to_thread(services.applications.opened_today_by_channel)
    started = {"portal": 0, "naukri": 0}
    async with driver.open_graph(services) as graph:
        for channel, cap in caps.items():
            left = cap - opened[channel]
            if left <= 0:
                continue
            jobs = await asyncio.to_thread(services.applications.candidates, left, channel)
            for job_id in jobs:
                try:
                    app = await driver.start(services, graph, job_id, s.runner.mode, http=ctx.http)
                except AlreadyOpen:
                    continue
                except Exception as exc:  # the row keeps last_error; `continue` retries it
                    report.problems.append(f"{job_id}: {_first(exc)}")
                    continue
                started[channel] += 1
                ctx.emit(f"  #{app['id']} {job_id}: {app['waiting_kind'] or app['stage']}")
    report.detail = (f"started {started['portal']} portal + {started['naukri']} Naukri "
                     f"({s.runner.mode}); today {opened['portal'] + started['portal']}/"
                     f"{caps['portal']} portal, {opened['naukri'] + started['naukri']}/"
                     f"{caps['naukri']} Naukri")  # fmt: skip


async def step_requests(ctx: RunContext, report: StepReport) -> None:
    from jobhunt.apply import driver

    services = ctx.services
    store = services.applications
    reqs = await asyncio.to_thread(store.open_requests)
    if not reqs:
        report.detail = "none queued"
        return
    done = 0
    async with driver.open_graph(services) as graph:
        for r in reqs:
            try:
                app = await driver.apply_request(services, graph, r, http=ctx.http)
            except Busy:
                continue  # still busy: next time
            except (driver.NotWaiting, driver.Finished, driver.LiveNeedsYou) as exc:
                await asyncio.to_thread(store.finish_request, r["id"], f"not applied: {exc}")
                continue
            except Exception as exc:
                report.problems.append(f"request #{r['id']}: {_first(exc)}")
                await asyncio.to_thread(store.finish_request, r["id"], f"failed: {_first(exc)}")
                continue
            what = app.get("waiting_kind") or app.get("outcome") or app["stage"]
            await asyncio.to_thread(store.finish_request, r["id"], f"applied: {what}")
            done += 1
    report.detail = f"{done} of {len(reqs)} queued decision(s) applied"


async def step_track(ctx: RunContext, report: StepReport) -> None:
    from jobhunt.tracker.graph import build

    services = ctx.services
    if services.gmail is None:
        report.status, report.detail = "skipped", "no Gmail token ([gmail] token_path)"
        return
    s = services.settings
    graph = build().compile(name="tracker")
    out = await graph.ainvoke({}, context=AppContext(services=services, http=ctx.http),
                              config={"max_concurrency": s.tracker.max_concurrency})  # fmt: skip
    sm = out["summary"]
    sorted_ = ", ".join(f"{n} {c}" for c, n in sorted(sm["sorted"].items())) or "nothing"
    report.detail = (f"{sm['fetched']} new mail, {sm['ignored']} ignored, sorted: {sorted_}; "
                     f"{sm['matched']} matched, {len(sm['unmatched'])} not")  # fmt: skip


STEPS: dict[str, Callable[[RunContext, StepReport], Awaitable[None]]] = {
    "discover": step_discover,
    "triage": step_triage,
    "continue": step_continue,
    "apply": step_apply,
    "requests": step_requests,
    "track": step_track,
}


# --------------------------------------------------------------------------
# the run
# --------------------------------------------------------------------------
async def _one(name: str, ctx: RunContext) -> StepReport:
    report = StepReport(name)
    limit = ctx.services.settings.runner.step_minutes.get(name, 30) * 60
    t0 = time.monotonic()
    try:
        # LEARN: a time limit per step, outside the graphs: a graph's own
        # TimeoutPolicy caps one node attempt, not a whole run of the graph.
        await asyncio.wait_for(STEPS[name](ctx, report), timeout=limit)
    except TimeoutError:
        report.status = "timeout"
        report.problems.append(f"stopped after {limit / 60:g} min")
    except Exception as exc:  # one step's failure never stops the next
        report.status = "failed"
        report.problems.append(_first(exc))
    report.seconds = round(time.monotonic() - t0, 1)
    if report.problems and report.status == "ok":
        report.status = "problems"
    return report


def write_status(paths: Any, status: dict[str, Any]) -> None:
    paths.state.mkdir(parents=True, exist_ok=True)
    tmp = paths.run_status.with_suffix(".tmp")
    tmp.write_text(json.dumps(status, indent=1), encoding="utf-8")
    tmp.replace(paths.run_status)  # readers (the console) never see half a file
    lines = []
    if paths.run_history.exists():
        lines = paths.run_history.read_text(encoding="utf-8").splitlines()[-(HISTORY_KEEP - 1) :]
    lines.append(json.dumps(status))
    paths.run_history.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_status(paths: Any) -> dict[str, Any] | None:
    try:
        return json.loads(paths.run_status.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def toast_text(status: dict[str, Any]) -> tuple[str, str] | None:
    """(title, body) worth a notification, or None."""
    problems, waiting = status["problems"], status["waiting"]
    if problems:
        return f"jobhunt: {len(problems)} problem(s)", "\n".join(p[:120] for p in problems[:3])
    n = sum(waiting.values())
    if n:
        what = ", ".join(f"{v} {k}" for k, v in sorted(waiting.items()))
        return f"jobhunt: {n} decision(s) wait for you", f"{what} · jobhunt console"
    return None


async def run_daily(services: Any, *, steps: list[str] | None = None,
                    emit: Callable[[str], None] = lambda _: None,
                    toast: bool | None = None, http: Any = None) -> dict[str, Any]:  # fmt: skip
    """Run the steps; write and return the status. Raises RunnerBusy if
    another run holds the lock. `http`: a client to use (tests); default: a new one."""
    s = services.settings
    lock = FileLock(s.paths.runner_lock, "another `jobhunt run`")
    if not await asyncio.to_thread(lock.try_acquire):
        raise RunnerBusy("another `jobhunt run` is still running (state/runner.lock)")
    try:
        names = steps or list(s.runner.steps)
        if bad := [n for n in names if n not in STEPS]:
            raise ValueError(f"unknown step(s): {', '.join(bad)} (known: {', '.join(STEPS)})")
        status: dict[str, Any] = {"started": utc_now(), "steps": [], "problems": []}
        async with contextlib.AsyncExitStack() as stack:
            if http is None:
                http = await stack.enter_async_context(HttpClient.from_settings(s))
            ctx = RunContext(services=services, http=http, emit=emit)
            for name in names:
                emit(f"{name}...")
                report = await _one(name, ctx)
                status["steps"].append(asdict(report))
                status["problems"] += [f"{name}: {p}" for p in report.problems]
                emit(f"  {report.status} ({report.seconds:g} s) {report.detail}")
                for p in report.problems:
                    emit(f"  ! {p}")
        status["waiting"] = await asyncio.to_thread(services.applications.waiting_counts)
        status["finished"] = utc_now()
        status["ok"] = not status["problems"]
        await asyncio.to_thread(write_status, s.paths, status)
        if (s.runner.toast if toast is None else toast) and (text := toast_text(status)):
            await asyncio.to_thread(notify.toast, s.paths.root, *text)
        return status
    finally:
        lock.release()
