"""The web console (M9, ADR-040): every decision the CLI offers, in your browser.

    uv run jobhunt console      ->  http://127.0.0.1:8765

It is a thin layer over the same functions the CLI calls (apply/driver.py):
a page reads the applications table (what waits) and the thread's pending
interrupt (what it waits WITH); a button resumes the thread with
Command(resume=...). Nothing about a thread lives in this process between two
requests: the checkpointer holds it (chapter 08).

Serving graphs from a web process (chapter 16):
* a resume can run for minutes (tailoring, a browser filling a form), so it
  runs as a BACKGROUND TASK after the redirect; the page shows "working"
  while the thread's lease is held and refreshes itself;
* the lease (core/applications.py) keeps this process, the daily run and the
  CLI from advancing one thread at once; if the run holds it, your decision
  is QUEUED (resume_requests) and the run applies it, except a live
  approval, which is never queued (ADR-030: submit permission belongs to an
  action you are watching);
* the tracker can run from a button, streaming its progress to the page as
  Server-Sent Events from graph.astream().

Safety (ADR-040): 127.0.0.1 only; requests for another Host refused (DNS
rebinding); every form carries a per-process token (a page on another site
cannot post here); templates escape everything (job titles and mail subjects
come from the internet); files only from state/artifacts.

Look (ADR-044): one stylesheet and one script, served from web/static by this
process (no CDN, no build step), and a Content-Security-Policy on every page
that allows only those: no inline script or style, no request to another site.
The dashboard's numbers come from web/view.py.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from jobhunt.apply import driver
from jobhunt.core.applications import Busy
from jobhunt.core.context import AppContext
from jobhunt.core.jobs import utc_now
from jobhunt.web import view

HERE = Path(__file__).parent
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
ARTIFACT_PREFIX = "state/artifacts/"
# LEARN: a Content-Security-Policy tells the browser what a page may load and
# run. 'self' only: the console's own CSS/JS, its own screenshots, its own SSE
# stream. An escaping bug that let a job title inject <script> would still not
# run it, and no font, chart or script is fetched from another site.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'none'")  # fmt: skip


def asset_version() -> str:
    """A short hash of the stylesheet and script: '/static/console.css?v=<hash>'
    makes the browser fetch them again only when they change."""
    h = hashlib.sha256()
    for name in ("console.css", "console.js"):
        h.update((HERE / "static" / name).read_bytes())
    return h.hexdigest()[:10]


def artifact_url(path: str | None) -> str | None:
    """'state/artifacts/forms/x/form.png' -> '/artifacts/forms/x/form.png'."""
    if not path:
        return None
    p = path.replace("\\", "/")
    if not p.startswith(ARTIFACT_PREFIX):
        return None
    return "/artifacts/" + quote(p[len(ARTIFACT_PREFIX) :])


def create_app(services: Any = None, *, extra_hosts: tuple[str, ...] = ()) -> FastAPI:
    if services is None:
        from jobhunt.core.services import default_services

        services = default_services()
    app = FastAPI(title="jobhunt console", docs_url=None, redoc_url=None, openapi_url=None)
    token = secrets.token_urlsafe(24)
    hosts = LOCAL_HOSTS | set(extra_hosts)
    flash: dict[int, str] = {}  # messages from background tasks, per application
    # Applications this console has resumed and not finished. A page shows them
    # as working from your click on: the redirect after the click usually
    # arrives before the background task has taken the thread's lease.
    running: set[int] = set()
    templates = Jinja2Templates(directory=str(HERE / "templates"))
    templates.env.filters["artifact"] = artifact_url
    templates.env.filters["when"] = view.when
    templates.env.globals.update(asset_v=asset_version(), BUCKETS=view.BUCKETS,
                                 bucket=view.bucket, STAGE_TONES=view.STAGE_TONES,
                                 MAIL_TONES=view.MAIL_TONES, VERDICTS=view.VERDICTS)  # fmt: skip
    paths = services.settings.paths
    app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")

    sections = {"home.html": "home", "apps.html": "apps", "app.html": "apps",
                "jobs.html": "jobs", "progress.html": "progress", "run.html": "run"}  # fmt: skip

    def page(request: Request, name: str, **ctx: Any) -> HTMLResponse:
        from jobhunt.runner import read_status

        # the sidebar on every page: where you are, what waits, the last run
        nav = {"active": sections.get(name, ""), "run": read_status(paths),
               "waiting": sum(services.applications.waiting_counts().values())}  # fmt: skip
        return templates.TemplateResponse(request, name, {"token": token, "nav": nav, **ctx})

    @app.middleware("http")
    async def local_only(request: Request, call_next: Any) -> Any:
        # LEARN: a page on any website can make your browser send requests to
        # 127.0.0.1. The Host check stops DNS rebinding (evil.example
        # resolving to 127.0.0.1); the form token (below) stops a foreign
        # page from posting a decision.
        if (request.url.hostname or "") not in hosts:
            return HTMLResponse("this console answers on 127.0.0.1 only", status_code=400)
        response = await call_next(request)
        if response.headers.get("content-type", "").startswith("text/html"):
            # pages only: a PDF or screenshot opens in the browser's own viewer
            response.headers["Content-Security-Policy"] = CSP
            # LEARN: "same-origin", not "no-referrer": under no-referrer Chrome
            # sends `Origin: null` with a form post, and checked_form (rightly)
            # refuses that as a foreign form, so every button failed. same-origin
            # keeps the real Origin for our own forms and still sends nothing to
            # the job sites the pages link to.
            response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    async def checked_form(request: Request) -> Any:
        form = await request.form()
        if not secrets.compare_digest(str(form.get("csrf", "")), token):
            raise HTTPException(403, "stale or foreign form: reload the page and try again")
        origin = request.headers.get("origin")
        if origin and urlparse(origin).hostname not in hosts:
            raise HTTPException(403, "a form from another site")
        return form

    def back(app_id: int, msg: str = "") -> RedirectResponse:
        url = f"/app/{app_id}" + (f"?msg={quote(msg)}" if msg else "")
        return RedirectResponse(url, status_code=303)

    async def resume_later(app_id: int, kind: str, payload: dict[str, Any], *,
                           allow_submit: bool = False) -> None:  # fmt: skip
        """The resume, after the response: runs the thread until its next pause."""
        req = {"application_id": app_id, "kind": kind, "payload": payload}
        try:
            await _resume(app_id, kind, payload, req, allow_submit)
        finally:
            running.discard(app_id)

    async def _resume(app_id: int, kind: str, payload: dict[str, Any], req: dict[str, Any],
                      allow_submit: bool) -> None:  # fmt: skip
        try:
            async with driver.open_graph(services) as graph:
                if kind == "decide":
                    await driver.decide(services, graph, app_id, payload["decision"],
                                        payload.get("note", ""),
                                        packet_hash=payload.get("packet_hash"),
                                        allow_submit=allow_submit)  # fmt: skip
                elif kind == "continue":
                    await driver.continue_(services, graph, app_id)
                elif kind == "start":  # a new attempt: run its thread to the first pause
                    app_row = await asyncio.to_thread(services.applications.get, app_id)
                    await driver.run_attempt(services, graph, app_row)
                else:
                    await driver.apply_request(services, graph, req)
        except Busy:
            if allow_submit or kind in ("continue", "start"):
                flash[app_id] = "Busy: another process is running this application. Try again " \
                                "in a minute (a live approval is never queued)."  # fmt: skip
            else:
                await asyncio.to_thread(services.applications.queue_request, app_id, kind,
                                        payload)  # fmt: skip
                flash[app_id] = "Queued: the daily run is working on this application and " \
                                "will apply your decision when it is done."  # fmt: skip
        except (driver.NotWaiting, driver.Finished, driver.LiveNeedsYou, KeyError) as exc:
            flash[app_id] = str(exc)
        except Exception as exc:  # the row's last_error says the rest
            flash[app_id] = f"It stopped: {type(exc).__name__}: {str(exc)[:200]}"

    def schedule(tasks: BackgroundTasks, app_id: int, kind: str, payload: dict[str, Any],
                 **kw: Any) -> None:  # fmt: skip
        running.add(app_id)
        tasks.add_task(resume_later, app_id, kind, payload, **kw)

    # ------------------------------------------------------------------ pages
    @app.get("/", response_class=HTMLResponse)
    async def home(request: Request) -> HTMLResponse:
        from jobhunt.runner import read_status

        store = services.applications
        data = await asyncio.to_thread(store.overview)
        return page(
            request, "home.html",
            status=await asyncio.to_thread(read_status, paths),
            o=view.overview(data, services.settings.caps),
            waiting=await asyncio.to_thread(store.listing, stages=("waiting",), limit=200),
            stuck=await asyncio.to_thread(store.stuck),
            recent=await asyncio.to_thread(store.listing, stages=("done", "rejected", "failed"),
                                           limit=8),
            queued=await asyncio.to_thread(store.open_requests),
            sent=await asyncio.to_thread(services.mail.progress, 8),
            next_up=await asyncio.to_thread(store.not_applied, 8),
        )  # fmt: skip

    @app.get("/apps", response_class=HTMLResponse)
    async def apps(request: Request) -> HTMLResponse:
        rows = await asyncio.to_thread(services.applications.listing, limit=300)
        for r in rows:
            r["bucket"] = view.bucket(r["stage"], r["outcome"])
        counts = {k: sum(1 for r in rows if r["bucket"] == k) for k in view.BUCKETS}
        return page(request, "apps.html", rows=rows, counts=counts)

    @app.get("/jobs", response_class=HTMLResponse)
    async def not_applied(request: Request) -> HTMLResponse:
        rows = await asyncio.to_thread(services.applications.not_applied, 300)
        return page(request, "jobs.html", rows=rows, submit_on=services.settings.submit.enabled,
                    msg=request.query_params.get("msg", ""))  # fmt: skip

    @app.get("/app/{app_id}", response_class=HTMLResponse)
    async def detail(request: Request, app_id: int, msg: str = "") -> HTMLResponse:
        try:
            row = await asyncio.to_thread(services.applications.get_with_job, app_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        # working: this console is resuming it (no second Save); busy: anyone
        # is, e.g. the daily run (your decision is queued for it).
        working = app_id in running
        busy = working or (bool(row["lease_owner"]) and (row["lease_until"] or "") > utc_now())
        note = flash.pop(app_id, "")
        payload, values = None, {}
        async with driver.open_graph(services) as graph:
            snap = await graph.aget_state(driver.thread_config(row))
            values = snap.values or {}
            if snap.interrupts:
                payload = snap.interrupts[0].value
        return page(
            request, "app.html", app=row, payload=payload, values=values, busy=busy,
            working=working, steps=view.steps(row, payload["kind"] if payload else None),
            job=await asyncio.to_thread(services.applications.job_status, row["job_id"]),
            submit_on=services.settings.submit.enabled,
            # a message from a finished task always; the link's own ("Working on
            # it...") only until the page shows the work itself
            msg=note or ("" if busy else msg),
            queued=await asyncio.to_thread(services.applications.open_requests, app_id),
        )  # fmt: skip

    @app.get("/progress", response_class=HTMLResponse)
    async def progress(request: Request) -> HTMLResponse:
        mail = services.mail
        rows = await asyncio.to_thread(mail.progress, 200)
        stages: dict[str, int] = {}
        for r in rows:
            stages[r["stage"]] = stages.get(r["stage"], 0) + 1
        return page(
            request, "progress.html", rows=rows, stages=stages,
            unmatched=await asyncio.to_thread(mail.listing, unmatched=True, limit=50),
            recent=await asyncio.to_thread(mail.listing, limit=30),
            gmail=services.gmail is not None,
        )  # fmt: skip

    @app.get("/run", response_class=HTMLResponse)
    async def run_page(request: Request) -> HTMLResponse:
        from jobhunt.runner import read_status

        history = []
        if paths.run_history.exists():
            lines = paths.run_history.read_text(encoding="utf-8").splitlines()[-20:]
            history = [json.loads(x) for x in reversed(lines) if x.strip()]
        status = read_status(paths)
        longest = max((s.get("seconds") or 0 for s in (status or {}).get("steps", [])), default=0)
        return page(request, "run.html", status=status, history=history, longest=longest or 1)

    @app.get("/artifacts/{path:path}")
    async def artifact(path: str) -> FileResponse:
        base = paths.artifacts.resolve()
        target = (base / path).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise HTTPException(404, "no such file")
        return FileResponse(target)

    # ---------------------------------------------------------------- actions
    @app.post("/app/{app_id}/decide")
    async def decide(request: Request, app_id: int, tasks: BackgroundTasks) -> RedirectResponse:
        form = await checked_form(request)
        decision = str(form.get("decision", ""))
        if decision not in ("approve", "reject"):
            raise HTTPException(400, "approve or reject")
        payload = {"decision": decision, "note": str(form.get("note", "")),
                   "packet_hash": str(form.get("packet_hash", "")) or None}  # fmt: skip
        row = await asyncio.to_thread(services.applications.get_with_job, app_id)
        live = form.get("live") == "1"
        allow = False
        if decision == "approve" and live:
            # The same two acts as `approve --submit`: say so, and type the company.
            typed = str(form.get("company", "")).strip().lower()
            if form.get("send") != "on" or typed != (row["company"] or "").strip().lower():
                return back(app_id, "Not sent: tick 'send it' and type the company name exactly.")
            allow = True
        schedule(tasks, app_id, "decide", payload, allow_submit=allow)
        return back(app_id, "Working on it...")

    @app.post("/app/{app_id}/answer")
    async def answer(request: Request, app_id: int, tasks: BackgroundTasks) -> RedirectResponse:
        form = await checked_form(request)
        if form.get("abandon") == "1":
            schedule(tasks, app_id, "decide", {"decision": "reject", "note": "gave up"})
            return back(app_id, "Giving up this application...")
        answers: dict[str, Any] = {}
        for key in {k for k in form if k.startswith("q:")}:
            values = [str(v) for v in form.getlist(key) if str(v).strip()]
            if values:
                answers[key[2:]] = values if len(values) > 1 else values[0]
        schedule(tasks, app_id, "answer", {"answers": answers})
        return back(app_id, "Working on it...")

    @app.post("/app/{app_id}/done")
    async def done(request: Request, app_id: int, tasks: BackgroundTasks) -> RedirectResponse:
        form = await checked_form(request)
        what = str(form.get("done", ""))
        if what not in ("applied", "skipped"):
            raise HTTPException(400, "applied or skipped")
        schedule(tasks, app_id, "handoff", {"done": what, "note": str(form.get("note", ""))})
        return back(app_id, "Recording it...")

    @app.post("/app/{app_id}/sent")
    async def sent(request: Request, app_id: int, tasks: BackgroundTasks) -> RedirectResponse:
        form = await checked_form(request)
        what = str(form.get("sent", ""))
        if what not in ("confirmed", "not_sent"):
            raise HTTPException(400, "confirmed or not_sent")
        schedule(tasks, app_id, "sent", {"sent": what, "note": str(form.get("note", ""))})
        return back(app_id, "Recording it...")

    @app.post("/job/start")
    async def start_job(request: Request, tasks: BackgroundTasks) -> RedirectResponse:
        """The Apply button on a job: a new attempt, run in the background to its
        first pause. Live or dry run, it never sends: a live one stops at the
        approval, where sending still needs "send it" and the company's name
        (ADR-030). A job already sent is refused; one in progress is shown."""
        from jobhunt.core.applications import AlreadyOpen

        form = await checked_form(request)
        job_id = str(form.get("job_id", "")).strip()
        mode = "live" if form.get("mode") == "live" else "dry_run"
        store = services.applications
        if not job_id or not await asyncio.to_thread(services.mail.job_exists, job_id):
            return RedirectResponse(f"/jobs?msg={quote('No such job.')}", status_code=303)
        status = await asyncio.to_thread(store.job_status, job_id)
        if status["sent"]:
            return RedirectResponse(f"/jobs?msg={quote('Already sent: not applying twice.')}",
                                    status_code=303)  # fmt: skip
        try:
            row = await driver.open_attempt(services, job_id, mode)
        except AlreadyOpen:
            if status["open_id"]:
                return back(status["open_id"], "This job already has an application in progress.")
            raise
        schedule(tasks, row["id"], "start", {})
        return back(row["id"], "Starting...")

    @app.post("/app/{app_id}/continue")
    async def cont(request: Request, app_id: int, tasks: BackgroundTasks) -> RedirectResponse:
        await checked_form(request)
        schedule(tasks, app_id, "continue", {})
        return back(app_id, "Continuing...")

    @app.post("/mail/{mail_id}/link")
    async def link(request: Request, mail_id: str) -> RedirectResponse:
        from jobhunt.tracker.rules import STAGE

        form = await checked_form(request)
        job_id = str(form.get("job_id", "")).strip()
        mail = services.mail
        row = await asyncio.to_thread(mail.get, mail_id)
        if not await asyncio.to_thread(mail.job_exists, job_id):
            return RedirectResponse(f"/progress?msg={quote('no job ' + job_id)}", status_code=303)
        cands = await asyncio.to_thread(mail.candidates)
        app_id = next((c["application_id"] for c in cands if c["job_id"] == job_id), None)
        await asyncio.to_thread(mail.matched, mail_id, job_id, app_id, "you")
        if stage := STAGE.get(row["category"] or ""):
            await asyncio.to_thread(mail.advance, job_id, stage, row["received_at"], mail_id)
        return RedirectResponse("/progress", status_code=303)

    # ----------------------------------------------- the tracker, streamed (SSE)
    @app.get("/track/stream")
    async def track_stream(csrf: str = "") -> StreamingResponse:
        if not secrets.compare_digest(csrf, token):
            raise HTTPException(403, "stale page: reload it")
        if services.gmail is None:
            raise HTTPException(409, "no Gmail token: set [gmail] token_path")

        async def events() -> AsyncIterator[str]:
            from jobhunt.tracker.graph import build

            # LEARN: Server-Sent Events: a response that stays open and sends
            # "data: ...\n\n" lines; the page's EventSource receives each one.
            # Each line is one item from graph.astream(): a batch sorted, a step done.
            graph = build().compile(name="tracker")
            cfg = {"max_concurrency": services.settings.tracker.max_concurrency}
            try:
                stream = graph.astream({}, context=AppContext(services=services), config=cfg,
                                       stream_mode=["updates", "custom"])  # fmt: skip
                async for mode, chunk in stream:
                    if mode == "custom":
                        yield f"data: {json.dumps(chunk)}\n\n"
                        continue
                    for node, update in chunk.items():
                        for r in (update or {}).get("sorted", []):
                            yield f"data: {json.dumps({'step': 'sorted_one', **r})}\n\n"
                        if node == "finish":
                            yield f"data: {json.dumps({'step': 'done', **update['summary']})}\n\n"
            except Exception as exc:
                yield f"data: {json.dumps({'step': 'error', 'error': str(exc)[:200]})}\n\n"
            yield "event: end\ndata: {}\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")

    app.state.services, app.state.token, app.state.flash = services, token, flash
    app.state.running = running
    return app
