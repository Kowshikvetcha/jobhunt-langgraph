"""The `jobhunt` command line (Typer + Rich).

M0: init, doctor, hello, budget, diagrams.  M1: discover, jobs, boards.
M2: triage, jobs --status, show, eval-triage (M10: eval).
M3: apply, pending, review, approve, reject, continue, threads, history, prune-threads.
M4: answer, answers list/add/delete/import/reindex.  M5: tailor.
M6: review --open, apply --live, approve --submit, continue --submit, sent, attempts.
M8: track, mail, progress.  M9: run, console, schedule.  gmail-login.
"""

from __future__ import annotations

import asyncio
import importlib.util
import socket
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from jobhunt.core.services import default_services

# Windows consoles default to a legacy code page; job titles contain characters
# like "—" that it can't show. Force UTF-8 output.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

app = typer.Typer(
    help="jobhunt — a job-application pipeline built on LangGraph.", no_args_is_help=True
)
console = Console()

# Graphs that `jobhunt diagrams` renders: name -> "module:attribute"
DIAGRAM_GRAPHS = {
    "jd_summary": "jobhunt.playground.jd_summary:graph",
    "discover": "jobhunt.discover.graph:graph",
    "triage": "jobhunt.triage.graph:graph",
    "application": "jobhunt.apply.graph:graph",
    "answers": "jobhunt.answers.graph:graph",
    "tailor": "jobhunt.tailor.graph:graph",
    "tracker": "jobhunt.tracker.graph:graph",
}
# Graphs that contain subgraphs get a second, expanded diagram (xray).
DIAGRAM_XRAY = {"application"}

STATUS_STYLE = {"ok": "green", "empty": "dim", "not_found": "yellow", "error": "red"}

PROVIDER_PACKAGES = {
    "openai": ("langchain_openai", "OPENAI_API_KEY"),
    "anthropic": ("langchain_anthropic", "ANTHROPIC_API_KEY"),
    "google_genai": ("langchain_google_genai", "GOOGLE_API_KEY"),
    "ollama": ("langchain_ollama", None),
}


def _status(ok: bool | None) -> str:
    return {True: "[green]ok[/]", False: "[red]FAIL[/]", None: "[yellow]warn[/]"}[ok]


@app.command()
def init() -> None:
    """First-time setup: create data/ and state/, .env and data/private_values.txt.

    Never overwrites existing files; safe to run again.
    """
    from jobhunt.core.settings import project_root
    from jobhunt.core.setup import init_project

    report = init_project(project_root())
    for item in report.created:
        console.print(f"[green]created[/] {item}")
    for item in report.kept:
        console.print(f"[dim]exists [/] {item}")
    console.print(
        "\nNext: put your OPENAI_API_KEY in .env, list your private values in "
        "data/private_values.txt and your job boards in data/boards.json, "
        "then run `uv run jobhunt doctor`."
    )


@app.command()
def doctor() -> None:
    """Check the environment, config, models, storage and privacy setup."""
    import os

    services = default_services()
    s = services.settings
    table = Table("check", "status", "detail", title="jobhunt doctor")

    # --- Python: the project's own interpreter, not a system one ---
    exe = Path(sys.executable)
    in_venv = sys.prefix != sys.base_prefix and (s.paths.root / ".venv") in exe.parents
    managed = "uv" in Path(sys.base_prefix).as_posix().lower()
    table.add_row("python", _status(in_venv and managed), f"{sys.version.split()[0]} at {exe}")

    # --- environment isolation (names only, never values) ---
    env = services.env
    if env is not None:
        table.add_row(
            ".env",
            _status(env.env_file_found or None),
            f"loaded: {', '.join(env.loaded) or '-'}",
        )
        table.add_row(
            "inherited vars removed",
            _status(True),
            ", ".join(env.removed_inherited) or "none",
        )

    # --- models per role ---
    for cfg in services.models.describe():
        pkg, key = PROVIDER_PACKAGES.get(cfg.provider, (None, None))
        has_pkg = pkg is None or importlib.util.find_spec(pkg) is not None
        has_key = key is None or bool(os.environ.get(key))
        detail = cfg.model
        if not has_pkg:
            detail += f"  (missing package {pkg}: `uv add {pkg.replace('_', '-')}`)"
        if not has_key:
            detail += f"  (missing {key} in .env)"
        table.add_row(f"model:{cfg.role}", _status(has_pkg and has_key), detail)

    # --- storage ---
    try:
        import sqlite3

        import sqlite_vec

        conn = sqlite3.connect(":memory:")
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        vec = conn.execute("select vec_version()").fetchone()[0]
        table.add_row("sqlite-vec", _status(True), f"sqlite {sqlite3.sqlite_version}, vec {vec}")
    except Exception as exc:  # pragma: no cover - environment specific
        table.add_row("sqlite-vec", _status(False), repr(exc))
    table.add_row("domain db", _status(True), str(s.paths.domain_db))

    # --- job boards (M1) ---
    from jobhunt.discover.registry import BoardsFileError, load_boards_file

    try:
        boards = load_boards_file(s.paths.boards_file)
        n = sum(len(v) for v in boards.values())
        detail = (
            f"{n} boards in data/boards.json"
            if s.paths.boards_file.exists()
            else ("data/boards.json missing: run `uv run jobhunt init`")
        )
        table.add_row("job boards", _status(n > 0 or None), detail)
    except BoardsFileError as exc:
        table.add_row("job boards", _status(False), str(exc))

    # --- profile for the triage LLM (M2) ---
    from jobhunt.triage.profile import ProfileMissing, load_fit_profile

    try:
        profile = load_fit_profile(s)
        table.add_row(
            "profile (triage)",
            _status(True),
            f"data/profile.md, {len(profile.text)} chars after masking "
            f"({profile.text.count('[redacted]')} values redacted)",
        )
    except ProfileMissing:
        table.add_row(
            "profile (triage)", _status(None), "data/profile.md missing: run `uv run jobhunt init`"
        )

    # --- facts for application forms (M4); counts only, never values ---
    from jobhunt.answers.facts import load_facts

    try:
        facts = load_facts(s.paths.facts)
        filled = sum(
            1
            for section in facts.model_dump().values()
            for v in section.values()
            if v not in ("", [], {})
        )
        detail = (f"data/facts.toml: {filled} facts filled" if s.paths.facts.exists()
                  else "data/facts.toml missing: run `uv run jobhunt init`")  # fmt: skip
        table.add_row("facts (answers)", _status(s.paths.facts.exists() or None), detail)
    except Exception as exc:  # a TOML or validation error
        table.add_row("facts (answers)", _status(False), f"data/facts.toml: {exc}"[:120])

    # --- budget ---
    spent = services.budget.spent_today()
    table.add_row(
        "llm budget today",
        _status(spent < services.budget.cap or None),
        f"${spent:.4f} of ${services.budget.cap:.2f}",
    )

    # --- privacy ---
    table.add_row(
        "private values list",
        _status(s.paths.private_values.exists() or None),
        "data/private_values.txt"
        + ("" if s.paths.private_values.exists() else " missing: run `uv run jobhunt init`"),
    )
    table.add_row(
        "tracing",
        _status(True if not s.tracing_enabled else bool(os.environ.get("LANGSMITH_API_KEY"))),
        f"{'on (anonymized), project ' + s.tracing.project if s.tracing_enabled else 'off'}",
    )

    # --- the form browser (M6a): launch = own headless Chrome; attach = CDP ---
    bcfg = services.settings.browser
    table.add_row(
        "form browser",
        _status(True),
        f"{bcfg.mode}" + (f" ({bcfg.channel or 'playwright chromium'}, "
                          f"{'headless' if bcfg.headless else 'visible'})"
                          if bcfg.mode == "launch" else f" ({bcfg.cdp_url})"),
    )  # fmt: skip
    with socket.socket() as sock:
        sock.settimeout(0.3)
        cdp_up = sock.connect_ex(("127.0.0.1", 9222)) == 0
    nk = services.settings.naukri
    needed = bcfg.mode == "attach" or nk.enabled
    table.add_row(
        "chrome cdp :9222",
        _status(cdp_up or (False if needed else None)),
        "reachable" if cdp_up else (
            "not running: start the automation Chrome (and log in to Naukri there)" if needed
            else "not running (needed for attach mode and Naukri)"),
    )  # fmt: skip

    # --- Naukri (M7): searched and applied to in that Chrome ---
    if nk.enabled:
        from jobhunt.discover.sources.naukri import search_urls

        pages = len(search_urls(nk))
        table.add_row(
            "naukri",
            _status(bool(pages) or False),
            f"on: {pages} search page(s), {min(pages, nk.pages_per_run)} per run"
            if pages else "on, but no keywords x cities (\\[naukri] keywords, cities)",
        )  # fmt: skip
    else:
        table.add_row("naukri", _status(None), "off (\\[naukri] enabled = false)")

    # --- live submits (M6b) ---
    scfg = services.settings.submit
    table.add_row(
        "live submit",
        _status(True if scfg.enabled else None),
        "enabled (\\[submit] enabled = true)" if scfg.enabled
        else "off: approved live applications are not sent (\\[submit] enabled)",
    )  # fmt: skip
    if services.gmail is None:
        table.add_row("gmail", _status(None if not scfg.require_gmail else False),
                      "no token configured (\\[gmail] token_path)")  # fmt: skip
    else:
        ok, detail = services.gmail.health()
        table.add_row("gmail", _status(ok), detail)
    if services.attempts is not None:
        open_ = services.attempts.open_blockers()
        table.add_row("unresolved submits", _status(not open_ or None),
                      f"{len(open_)} waiting for `jobhunt sent`" if open_ else "none")  # fmt: skip

    # --- other ATS forms (M6c) ---
    fa = services.settings.form_agent
    table.add_row(
        "form agent",
        _status(True if fa.enabled else None),
        f"on (role {fa.role}, ≤{fa.max_model_calls} model calls): reads forms the page "
        "does not label" if fa.enabled else "off: such forms are handed to you (\\[form_agent])",
    )  # fmt: skip

    # --- the daily run (M9) ---
    from jobhunt.runner import read_status

    last_run = read_status(services.settings.paths)
    table.add_row(
        "daily run",
        _status(None if last_run is None else last_run["ok"]),
        "never run: `jobhunt run`, then `jobhunt schedule`" if last_run is None
        else f"{last_run['finished'][:16]}: "
        + ("ok" if last_run["ok"] else f"{len(last_run['problems'])} problem(s)"),
    )  # fmt: skip

    # --- the tracker (M8) ---
    last = services.mail.last_run() if services.mail is not None else None
    table.add_row(
        "tracker",
        _status(True if last else None),
        f"last run {last['finished_at'][:16]}; mail: {services.mail.counts()}" if last
        else "never run: `jobhunt track` (needs Gmail)",
    )  # fmt: skip

    console.print(table)


@app.command()
def hello(
    jd: Annotated[
        Path | None,
        typer.Option(help="Job-description text file (default: samples/jd_example.txt)"),
    ] = None,
) -> None:
    """Run the M0 learning graph (jd_summary) and stream each node's update."""
    from jobhunt.core.context import AppContext
    from jobhunt.core.tracing import traced
    from jobhunt.playground.jd_summary import graph

    services = default_services()
    jd = jd or services.settings.paths.samples / "jd_example.txt"
    text = jd.read_text(encoding="utf-8")

    async def run() -> dict:
        final: dict = {}
        # LEARN: stream_mode="updates" yields {node_name: partial_update} after
        # each node finishes — you watch the graph walk its edges.
        async for chunk in graph.astream(
            {"jd_text": text},
            context=AppContext(services=services),
            stream_mode="updates",
        ):
            for node, update in chunk.items():
                keys = ", ".join(update or {}) or "(no change)"
                console.print(f"[bold cyan]{node}[/] -> {keys}")
                verdict = (update or {}).get("verdict")
                if node == "judge" and verdict and not verdict["grounded"]:
                    console.print(f"   [yellow]judge rejected:[/] {verdict['unsupported']}")
                    console.print(f"   [yellow]feedback:[/] {verdict['feedback']}")
                final.update(update or {})
        return final

    with traced(services.settings, tags=["hello"]):
        result = asyncio.run(run())

    if result.get("error"):
        console.print(f"[red]stopped:[/] {result['error']}")
    console.print_json(data={"summary": result.get("summary"), "verdict": result.get("verdict")})


@app.command()
def budget() -> None:
    """Show today's LLM spend by role."""
    services = default_services()
    table = Table("role", "model", "calls", "in tok", "out tok", "usd", title="LLM spend today")
    for row in services.budget.by_role_today():
        table.add_row(
            row["role"],
            row["model"],
            str(row["calls"]),
            str(row["input_tokens"]),
            str(row["output_tokens"]),
            f"{row['cost_usd']:.4f}",
        )
    console.print(table)
    console.print(f"spent ${services.budget.spent_today():.4f} of ${services.budget.cap:.2f}")


def _print_result(r: dict) -> None:
    style = STATUS_STYLE.get(r["status"], "white")
    probe = " [dim](new board)[/]" if r["origin"] == "candidate" else ""
    ms = f"{r['duration_ms']:>6} ms" if r.get("duration_ms") is not None else "         "
    line = (
        f"  [{style}]{r['status']:<9}[/] {r['source_id']:<40} "
        f"{r['jobs_seen']:>5} jobs {r['jobs_new']:>4} new {ms}{probe}"
    )
    console.print(line, highlight=False)
    if r.get("error"):
        console.print(f"            [{style}]{r['error'][:160]}[/]", highlight=False)


@app.command()
def discover(
    only: Annotated[
        list[str] | None,
        typer.Option(help="Fetch only this source, e.g. greenhouse:acme or feed:remotive."),
    ] = None,
    feeds: Annotated[bool, typer.Option(help="Include the remote-job feeds.")] = True,
    sites: Annotated[
        bool, typer.Option(help="Include Naukri (your automation Chrome), if [naukri] enabled.")
    ] = True,
    discovery: Annotated[
        bool, typer.Option(help="Probe new boards linked from new job descriptions.")
    ] = True,
    fresh: Annotated[bool, typer.Option(help="Ignore cached HTTP responses.")] = False,
) -> None:
    """Fetch every job board and feed in parallel and save the postings (M1);
    read Naukri's search pages in your automation Chrome (M7)."""
    from jobhunt.core.context import AppContext
    from jobhunt.core.http import HttpClient
    from jobhunt.core.tracing import traced
    from jobhunt.discover.graph import build, site_timeout
    from jobhunt.discover.registry import BoardsFileError

    services = default_services()
    s = services.settings
    graph = build(site=site_timeout(s.naukri)).compile(name="discover")
    inputs: dict = {"include_feeds": feeds, "include_sites": sites, "discovery": discovery}
    if only:
        inputs["only"] = only

    async def run() -> dict:
        summary: dict = {}
        async with HttpClient.from_settings(s, fresh=fresh) as http:
            # LEARN: max_concurrency caps how many tasks of one super-step run
            # at the same time — here, how many sources are fetched at once.
            # LEARN: two stream modes at once: "updates" (each node's output) and
            # "custom" (what a node sends through runtime.stream_writer — here
            # the Naukri scan's progress). Each item is then (mode, chunk).
            async for mode, chunk in graph.astream(
                inputs,
                context=AppContext(services=services, http=http),
                config={"max_concurrency": s.discover.max_concurrency},
                stream_mode=["updates", "custom"],
            ):
                if mode == "custom":
                    console.print(f"  [dim]{chunk['source']}: page {chunk['page']}/{chunk['of']}, "
                                  f"{chunk['cards']} fresh card(s), {chunk['new']} new so far[/]",
                                  highlight=False)  # fmt: skip
                    continue
                for node, update in chunk.items():
                    update = update or {}
                    if node == "plan_sources":
                        console.print(f"fetching {len(update['sources'])} sources...")
                    for r in update.get("results", []):
                        _print_result(r)
                    if node == "collect" and update.get("candidates"):
                        n = len(update["candidates"])
                        console.print(f"probing {n} new boards found in job descriptions...")
                    if node == "finish":
                        summary = update["summary"]
        return summary

    try:
        with traced(s, tags=["discover"]):
            summary = asyncio.run(run())
    except BoardsFileError as exc:
        console.print(f"[red]data/boards.json:[/] {exc}")
        raise typer.Exit(1) from exc

    console.print(
        f"\n[bold]{summary['sources']} sources[/]: [green]{summary['ok']} ok[/], "
        f"{summary['empty']} empty, [yellow]{summary['not_found']} not found[/], "
        f"[red]{summary['error']} failed[/]. "
        f"Jobs: {summary['jobs_seen']} seen, [bold]{summary['jobs_new']} new[/]."
    )
    if summary["probed"]:
        found = ", ".join(summary["discovered"]) or "none"
        console.print(f"New boards: probed {summary['probed']}, added: {found}")
    if summary["not_found"] or summary["error"]:
        console.print("[dim]Board health over time: `uv run jobhunt boards`[/]")


VERDICT_STYLE = {
    "qualified": "green",
    "needs_me": "yellow",
    "skipped": "dim",
    "pending": "cyan",
}


@app.command()
def triage(
    limit: Annotated[int, typer.Option(help="Look at no more than N jobs (newest first).")] = 0,
    llm: Annotated[bool, typer.Option(help="Use the LLM fit assessment and judge.")] = True,
    retriage: Annotated[
        bool, typer.Option(help="Re-check jobs already decided under the same settings.")
    ] = False,
    job: Annotated[list[str] | None, typer.Option(help="Only this job id (repeatable).")] = None,
) -> None:
    """Rules, then LLM fit, then a judge for borderline jobs (M2)."""
    from langgraph.cache.sqlite import SqliteCache

    from jobhunt.core.context import AppContext
    from jobhunt.core.http import HttpClient
    from jobhunt.core.tracing import traced
    from jobhunt.triage.graph import build
    from jobhunt.triage.profile import ProfileMissing

    services = default_services()
    s = services.settings
    s.paths.state.mkdir(parents=True, exist_ok=True)
    # LEARN: the cache backend is given at compile time. SqliteCache persists
    # across runs, so a re-run (or a run after a crash) never pays twice.
    graph = build(cache_days=s.triage.llm.cache_days).compile(
        cache=SqliteCache(path=str(s.paths.llm_cache_db)), name="triage"
    )
    inputs: dict = {"limit": limit, "llm": llm, "retriage": retriage}
    if job:
        inputs["job_ids"] = job

    async def run() -> dict:
        summary: dict = {}
        assessed = 0
        total = 0
        async with HttpClient.from_settings(s) as http:
            async for chunk in graph.astream(
                inputs,
                context=AppContext(services=services, http=http),
                config={"max_concurrency": s.triage.llm.max_concurrency},
                stream_mode="updates",
            ):
                for node, update in chunk.items():
                    update = update or {}
                    if node == "select_jobs":
                        c = update["counts"]
                        console.print(
                            f"{c['considered']} jobs to triage: {c['skipped']} skipped by title, "
                            f"{len(update['title_passed'])} to check further"
                            + (
                                f", {len(update['need_jd'])} descriptions to fetch"
                                if update["need_jd"]
                                else ""
                            )
                        )
                    elif node == "apply_rules":
                        c = update["counts"]
                        total = c["llm_candidates"]
                        console.print(
                            f"rules: {c.get('skipped', 0)} skipped, "
                            f"{c.get('needs_me', 0)} for you to decide, "
                            f"{c.get('qualified', 0)} qualified"
                            + (f"; {total} passed every rule -> LLM fit" if total else "")
                        )
                    elif node.endswith("assess_fit"):
                        assessed += 1
                        if assessed % 10 == 0 or assessed == total:
                            console.print(f"  assessed {assessed}/{total}")
                    elif node == "review" and update.get("borderline"):
                        n = len(update["borderline"])
                        console.print(f"{n} borderline -> judge")
                    elif node == "finish":
                        summary = update["summary"]
        return summary

    try:
        with traced(s, tags=["triage"]):
            summary = asyncio.run(run())
    except ProfileMissing as exc:
        console.print(f"[red]No profile:[/] {exc}")
        raise typer.Exit(1) from exc

    console.print(
        f"\n[bold]{summary['considered']} jobs[/]: "
        f"[green]{summary['qualified']} qualified[/], "
        f"[yellow]{summary['needs_me']} for you[/], {summary['skipped']} skipped, "
        f"[cyan]{summary['pending']} pending[/]. "
        f"LLM: {summary['assessed']} assessed, {summary['judged']} judged, "
        f"${summary['spent_usd']:.4f}."
    )
    if summary["pending"]:
        console.print("[cyan]Pending jobs (budget or LLM errors) are retried on the next run.[/]")
    console.print(
        "[dim]Lists: `uv run jobhunt jobs --status qualified` · "
        "details: `uv run jobhunt show <job id>`[/]"
    )


def _print_eval(report: dict) -> None:
    from jobhunt.evals.suites import SUITES

    suite = SUITES[report["suite"]]
    key = report["primary"]
    table = Table("case", "what", "got", "expected", "ok",
                  title=f"{report['suite']}: {suite.what}")  # fmt: skip
    for r in report["rows"]:
        ok = r["scores"].get(key)
        mark = "[green]yes[/]" if ok else ("[red]ERROR[/]" if r["error"] else "[red]NO[/]")
        got = suite.got(r["outputs"]) if r["outputs"] else (r["error"] or "")[:60]
        table.add_row(r["case"], suite.show(r["inputs"])[:52], got[:44], suite.want(r["reference"]),
                      mark)  # fmt: skip
    console.print(table)
    parts = []
    for k, v in report["summary"].items():
        if v["score"] is None or (k == "errors" and not v["score"]):
            continue
        val = f"{v['score']:.0%}" if k != "errors" else str(v["score"])
        parts.append(f"{k} [bold]{val}[/]" + (f" ({v['comment']})" if v["comment"] else ""))
    console.print(" · ".join(parts), highlight=False)
    m = report["meta"]
    batch = f", batch {m['batch_size']}" if "batch_size" in m else ""
    console.print(f"[dim]prompt {m.get('prompt')}, models {m['models']}{batch} · "
                  f"${report['cost_usd']:.4f} · {report['path']}[/]", highlight=False)  # fmt: skip
    if report["experiment"]:
        console.print(f"LangSmith experiment: [bold]{report['experiment']}[/] "
                      f"(dataset jobhunt-{report['suite']})")  # fmt: skip
    for f in report["flipped"]:
        word = "[green]now right[/]" if f["now"] > f["before"] else "[red]now wrong[/]"
        console.print(f"  {f['case']}: {word} (was {f['before']:.0%}, now {f['now']:.0%})",
                      highlight=False)  # fmt: skip


@app.command("eval")
def eval_cmd(
    suites: Annotated[
        list[str] | None, typer.Argument(help="fit, answers, mail (default: all three).")
    ] = None,
    langsmith: Annotated[
        bool, typer.Option(help="Upload the dataset and the run to LangSmith (needs a key).")
    ] = False,
    batch: Annotated[int, typer.Option(help="mail: emails per LLM call.")] = 0,
    repeat: Annotated[int, typer.Option(help="Run each case N times (consistency).")] = 1,
) -> None:
    """Measure the LLM steps on fictional labelled cases (M10): real model calls."""
    from jobhunt.evals.harness import EvalSetupError, run_suite
    from jobhunt.evals.suites import SUITES

    services = default_services()
    names = suites or list(SUITES)

    async def run() -> None:
        for name in names:
            report = await run_suite(services, name, langsmith=langsmith,
                                     batch_size=batch or None, repetitions=repeat)  # fmt: skip
            _print_eval(report)
            console.print()

    try:
        asyncio.run(run())
    except EvalSetupError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from exc


@app.command("eval-triage")
def eval_triage() -> None:
    """The triage LLM stage on its labelled cases: same as `jobhunt eval fit`."""
    eval_cmd(["fit"], langsmith=False, batch=0, repeat=1)


@app.command()
def jobs(
    limit: Annotated[int, typer.Option(help="How many to show.")] = 20,
    new: Annotated[bool, typer.Option(help="Only jobs first seen in the last run.")] = False,
    status: Annotated[
        str | None,
        typer.Option(help="Triage verdict: qualified, needs_me, skipped or pending."),
    ] = None,
) -> None:
    """List discovered jobs, or jobs with a given triage verdict."""
    services = default_services()
    if status:
        table = Table("fit", "score", "verdict", "reason", "company", "title", "location", "id")
        for j in services.triage.listing(status, limit):
            style = VERDICT_STYLE.get(j["verdict"], "white")
            table.add_row(
                "-" if j["fit_score"] is None else str(j["fit_score"]),
                "-" if j["stack_score"] is None else f"{j['stack_score']:.1f}",
                f"[{style}]{j['verdict']}[/]",
                j["reason_code"],
                j["company"],
                j["title"],
                j["location"],
                j["job_id"],
            )
        console.print(table)
        counts = services.triage.counts()
        console.print(" · ".join(f"{k} {v}" for k, v in sorted(counts.items())))
        return
    repo = services.jobs
    run_id = None
    if new and (last := repo.last_run()):
        run_id = last["run_id"]
    table = Table("first seen", "source", "company", "title", "location", title="jobs")
    for j in repo.recent_jobs(limit, run_id=run_id):
        table.add_row(j["first_seen"][:10], j["source"], j["company"], j["title"], j["location"])
    console.print(table)
    console.print(f"{repo.count_jobs()} jobs in the database")


@app.command()
def show(job_id: Annotated[str, typer.Argument(help="A job id from `jobhunt jobs`.")]) -> None:
    """Everything triage decided about one job, with its evidence."""
    t = default_services().triage.get(job_id)
    if not t:
        console.print(f"[red]No triage record for {job_id}[/] (run `uv run jobhunt triage`)")
        raise typer.Exit(1)
    style = VERDICT_STYLE.get(t["verdict"], "white")
    console.print(f"[bold]{t['title']}[/] — {t['company']} ({t['location'] or '?'})")
    console.print(t["url"], highlight=False)
    console.print(
        f"verdict [{style}]{t['verdict']}[/] ({t['reason_code']}, stage {t['stage']})"
        + (f", fit {t['fit_score']}/100" if t["fit_score"] is not None else "")
    )
    for reason in t.get("reasons") or []:
        console.print(f"  - {reason}", highlight=False)
    if t["work_mode"]:
        console.print(
            f"work mode: {t['work_mode']} ({(t['work_evidence'] or '')[:120]})", highlight=False
        )
    if t["years_min"]:
        console.print(f"years: {t['years_min']}-{t['years_max']} ({t['year_evidence'][:100]})")
    if t["stack_score"] is not None:
        terms = ", ".join(f"{k} {v:+g}" for k, v in (t.get("stack_terms") or {}).items())
        console.print(f"keyword score: {t['stack_score']} ({terms or 'no terms matched'})")
    if fit := t.get("fit"):
        console.print(
            f"\n[bold]LLM fit[/] ({(t.get('models') or {}).get('fit', '?')}): {fit['summary']}"
        )
        table = Table("requirement", "importance", "met", "evidence")
        for r in fit["requirements"]:
            met_style = {"yes": "green", "partial": "yellow", "no": "red"}[r["met"]]
            table.add_row(r["text"], r["importance"], f"[{met_style}]{r['met']}[/]", r["evidence"])
        console.print(table)
        if fit["dealbreakers"]:
            console.print(f"[red]dealbreakers:[/] {'; '.join(fit['dealbreakers'])}")
        console.print(f"rationale: {fit['rationale']}", highlight=False)
    if jv := t.get("judge"):
        console.print(
            f"\n[bold]judge[/] ({(t.get('models') or {}).get('judge', '?')}): "
            f"{jv['recommended']} — {jv['reason']}",
            highlight=False,
        )
        for c in jv["corrections"]:
            console.print(f"  correction: {c}", highlight=False)


# ---------------------------------------------------------------------------
# M5: tailor one résumé (outside any application thread)
# ---------------------------------------------------------------------------
@app.command()
def tailor(
    job_id: Annotated[str, typer.Argument(help="A job id from `jobhunt jobs`.")],
    no_llm: Annotated[
        bool, typer.Option("--no-llm", help="Rules only: your bullets reordered, no LLM.")
    ] = False,
    no_pdf: Annotated[bool, typer.Option("--no-pdf", help="Markdown + HTML only.")] = False,
) -> None:
    """Tailor your résumé to one job and show what changed (no application, nothing sent)."""
    from jobhunt.core.context import AppContext
    from jobhunt.tailor.graph import graph

    services = default_services()
    if no_llm:
        services.settings.tailor.llm = False
    if no_pdf:
        services.settings.tailor.pdf = False
    rows = services.triage.jobs_with_text([job_id])
    if not rows:
        console.print(f"[red]No job {job_id}[/] (see `uv run jobhunt jobs`)")
        raise typer.Exit(1)
    job = {k: rows[0][k] for k in ("title", "company", "location", "url")}
    console.print(f"[bold]{job['title']}[/] — {job['company']} ({job['location']})")
    spent = services.budget.spent_today()
    # LEARN: the same compiled subgraph the application thread calls, invoked on
    # its own: no checkpointer, no thread — a one-shot run (Studio does the same).
    out = asyncio.run(
        graph.ainvoke({"job_id": job_id, "job": job}, context=AppContext(services=services))
    )
    _print_resume(out["tailored"])
    cost = services.budget.spent_today() - spent
    if cost:
        console.print(f"[dim]LLM cost: ${cost:.4f}[/]")


# ---------------------------------------------------------------------------
# M3: application threads (pause for review/approval, resume from any process)
# ---------------------------------------------------------------------------
STAGE_STYLE = {"waiting": "yellow", "running": "cyan", "done": "green", "rejected": "dim",
               "failed": "red"}  # fmt: skip


def _app_runner(fn):
    """Run `fn(services, graph)` inside one checkpointer connection and turn the
    expected errors into readable messages."""
    from jobhunt.apply.driver import Finished, NotWaiting, open_graph
    from jobhunt.core.applications import AlreadyOpen, Busy

    services = default_services()

    async def go():
        from jobhunt.core.http import HttpClient

        async with (
            open_graph(services) as graph,
            HttpClient.from_settings(services.settings) as http,
        ):
            return await fn(services, graph, http)

    try:
        return asyncio.run(go())
    except (AlreadyOpen, Busy, Finished, NotWaiting, KeyError) as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from exc


def _print_app_line(a: dict) -> None:
    style = STAGE_STYLE.get(a["stage"], "white")
    what = a["waiting_kind"] if a["stage"] == "waiting" else (a["outcome"] or "")
    console.print(
        f"  #{a['id']:<4} [{style}]{a['stage']:<8}[/] {what:<18} {a['job_id']}", highlight=False
    )
    if a.get("last_error"):
        console.print(f"        [red]{a['last_error'][:160]}[/]", highlight=False)


RESUME_STYLE = {"tailored": "green", "tailored_with_reverts": "yellow", "baseline": "cyan",
                "missing": "red", "invalid": "red"}  # fmt: skip
BULLET_MARK = {"rewritten": ("~", "green"), "kept": ("=", "dim"), "reverted": ("↩", "yellow")}


def _print_resume(r: dict) -> None:
    """The résumé part of an approval: where the file is and what changed."""
    style = RESUME_STYLE.get(r.get("status", ""), "white")
    console.print(f"\n[bold]résumé[/] [{style}]{r.get('status')}[/]"
                  + (f" — {r['reason']}" if r.get("reason") else ""), highlight=False)  # fmt: skip
    if r.get("status") in (None, "missing", "invalid", "not_built"):
        return
    pages = f", {r['pages']} page(s)" if r.get("pages") else ""
    console.print(f"  file: {r['file']}{pages} · sha256 {r['sha256'][:12]}", highlight=False)
    if r.get("pdf_error"):
        console.print(f"  [red]PDF not written: {r['pdf_error']}[/]", highlight=False)
    rounds = "; ".join(f"round {c['round']}: {c['by']} found {c['problems']}"
                       for c in r.get("checks", []))  # fmt: skip
    if rounds:
        console.print(f"  checks: {rounds}", highlight=False)
    cov = r["coverage"]
    console.print(f"  job keywords covered: {cov['before']} → {cov['after']}"
                  + (f" (missing: {', '.join(cov['missing'][:6])})" if cov["missing"] else ""),
                  highlight=False)  # fmt: skip
    if r.get("stack_line"):
        console.print(f"  {r['stack_line'].replace('**', '')}", highlight=False)
    if r.get("projects"):
        console.print(f"  projects added: {', '.join(r['projects'])}", highlight=False)
    if r.get("notes"):
        console.print(f"  [dim]writer's note: {r['notes']}[/]", highlight=False)
    ch = r["changes"]
    if ch["summary"]["after"] != ch["summary"]["before"]:
        console.print("  [bold]summary[/]", highlight=False)
        console.print(f"    [red]- {ch['summary']['before']}[/]", highlight=False)
        console.print(f"    [green]+ {ch['summary']['after']}[/]", highlight=False)
    for role in ch["roles"]:
        console.print(f"  [bold]{role['role']}[/]", highlight=False)
        for b in role["bullets"]:
            mark, colour = BULLET_MARK.get(b["status"], ("?", "white"))
            console.print(f"    [{colour}]{mark} {b['text']}[/]", highlight=False)
            if b["status"] == "rewritten":
                for src in b["from"]:
                    console.print(f"        [dim]from: {src}[/]", highlight=False)
        for d in role["dropped"]:
            console.print(f"    [red]- dropped: {d}[/]", highlight=False)
    console.print(f"  [dim]~ rewritten (checked)  = your wording  ↩ reverted to your wording · "
                  f"full diff: {r['diff']}[/]", highlight=False)  # fmt: skip


FORM_STYLE = {"filled": "green", "problems": "red", "error": "red", "refused": "red",
              "blocked": "yellow", "unavailable": "yellow", "not_supported": "dim",
              "handoff": "yellow", "skipped": "dim", "not_filled": "dim", "ready": "green",
              "closed": "dim"}  # fmt: skip


def _print_outcome(outcome: dict | None) -> None:
    """After a decision: why it ended so, and what Naukri's drawer was told (M7)."""
    if not outcome:
        return
    if outcome.get("reason"):
        console.print(f"  [dim]{outcome['reason'][:300]}[/]", highlight=False)
    steps = (outcome.get("drawer") or {}).get("steps") or []
    if steps:
        console.print("  Naukri's questions after Apply:", highlight=False)
        for st in steps:
            given = "[dim](skipped)[/]" if st["answer"] is None else str(st["answer"])
            console.print(f"    {st['question'][:70]} → {given}  [dim]({st['source']})[/]",
                          highlight=False)  # fmt: skip


def _print_form(f: dict) -> None:
    """The form part of an approval: every field as the page held it when read back."""
    style = FORM_STYLE.get(f.get("status", ""), "white")
    reason = f" — {f['reason']}" if f.get("reason") else ""
    console.print(f"\n[bold]form[/] [{style}]{f.get('status')}[/]{reason}", highlight=False)
    if not f.get("fields"):
        return
    ok = sum(1 for x in f["fields"] if x["ok"])
    by = f" · questions read from {f['read_by']}" if f.get("read_by") else ""
    console.print(f"  {ok}/{len(f['fields'])} fields read back as approved{by} · dry run: "
                  "nothing was submitted", highlight=False)  # fmt: skip
    table = Table("field", "wanted", "the form holds", "", show_lines=False)
    for x in f["fields"]:
        mark = "[green]✓[/]" if x["ok"] else "[red]✗[/]"
        table.add_row(x["label"][:60], str(x["wanted"])[:50], str(x["got"])[:50], mark)
    console.print(table)
    for line in f.get("problems", []):
        console.print(f"  [red]problem: {line}[/]", highlight=False)
    for line in f.get("warnings", []):
        console.print(f"  [yellow]warning: {line}[/]", highlight=False)
    if f.get("screenshot"):
        console.print(f"  screenshot: {f['screenshot']}  [dim](review <#> --open)[/]",
                      highlight=False)  # fmt: skip


def _print_payload(app: dict, payload: dict) -> None:
    kind = payload.get("kind")
    console.print(f"[bold]#{app['id']}[/] {app['thread_id']} — waiting for your [yellow]{kind}[/]")
    job = payload.get("job") or payload.get("packet", {}).get("job", {})
    console.print(f"[bold]{job.get('title')}[/] — {job.get('company')} ({job.get('location')})")
    console.print(job.get("url", ""), highlight=False)
    if kind == "review":
        t = payload["triage"]
        console.print(f"\n{payload['question']}")
        fit = f", fit {t['fit_score']}/100" if t["fit_score"] is not None else ""
        console.print(f"triage: {t['verdict']} ({t['reason_code']}){fit}")
        for r in t.get("reasons", [])[:5]:
            console.print(f"  - {r}", highlight=False)
        if t.get("judge"):
            console.print(f"judge: {t['judge']}", highlight=False)
        return
    if kind == "check_sent":
        console.print(f"\n[bold yellow]{payload['question']}[/]", highlight=False)
        console.print(f"attempt #{payload.get('attempt_id')}: {payload.get('detail', '')}",
                      highlight=False)  # fmt: skip
        if payload.get("screenshot"):
            console.print(f"screenshot after the click: {payload['screenshot']}", highlight=False)
        console.print(f"[dim]Answer: `jobhunt sent {app['id']} confirmed` or "
                      f"`jobhunt sent {app['id']} not_sent`[/]")  # fmt: skip
        return
    if kind == "handoff":
        console.print(f"\n[bold yellow]{payload['question']}[/]", highlight=False)
        if payload.get("reason"):
            console.print(f"why: {payload['reason']}", highlight=False)
        r = payload.get("resume") or {}
        if r.get("file"):
            console.print(f"résumé: {r['file']} ({r.get('status')})", highlight=False)
        console.print(f"[dim]Then: `jobhunt done {app['id']} applied` or "
                      f"`jobhunt done {app['id']} skipped`[/]")  # fmt: skip
        return
    if kind == "questions":
        console.print(f"\n{len(payload['questions'])} question(s) need your answer:")
        for i, q in enumerate(payload["questions"], 1):
            console.print(f"\n[bold]{i}. {q['label']}[/]  [dim]({q['id']})[/]", highlight=False)
            for n, opt in enumerate(q["options"], 1):
                console.print(f"     {n}) {opt}", highlight=False)
            console.print(f"   [dim]why asked: {q['why']}[/]", highlight=False)
            if q.get("suggestion"):
                console.print(f"   [dim]suggestion: {q['suggestion']}[/]", highlight=False)
        for err in payload.get("errors", []):
            console.print(f"[red]{err}[/]", highlight=False)
        return
    p = payload["packet"]
    t = p["triage"]
    console.print(f"\nfit {t['fit_score']}/100 — {t['summary']}", highlight=False)
    if t["gaps"]:
        console.print(f"gaps: {'; '.join(t['gaps'])}", highlight=False)
    console.print(f"channel: {p['channel']} · mode: [bold]{p['mode']}[/]")
    if p["mode"] == "live":
        console.print("[bold red]LIVE: approving this packet with --submit SENDS the "
                      "application.[/]")  # fmt: skip
    _print_resume(p["resume"])
    a = p["answers"]
    console.print(f"answers ({a.get('source', '')}):")
    table = Table("question", "answer", "from", show_lines=False)
    for item in a.get("items", []):
        answer = item["answer"]
        if isinstance(answer, list):
            answer = "; ".join(answer)
        shown = "[dim](left blank)[/]" if item["status"] == "skip" else str(answer)
        table.add_row(item["label"], shown, item["source"])
    console.print(table)
    _print_form(p["form"])
    console.print(f"packet [bold]{payload['packet_hash']}[/]")
    if payload.get("error"):
        console.print(f"[red]{payload['error']}[/]")


@app.command()
def apply(
    job_ids: Annotated[list[str] | None, typer.Argument(help="Job ids to apply to.")] = None,
    top: Annotated[
        int, typer.Option(help="Start the N best qualified jobs without an application.")
    ] = 0,
    live: Annotated[
        bool, typer.Option("--live", help="A LIVE attempt: sent once you approve it with --submit.")
    ] = False,
) -> None:
    """Start an application thread per job (dry run unless --live); each pauses for you."""
    from jobhunt.apply import driver

    async def run(services, graph, http):
        ids = list(job_ids or [])
        if top:
            left = services.settings.caps.portal_per_day - services.applications.opened_today()
            if left <= 0:
                console.print("[yellow]Today's application cap is reached.[/]")
            ids += services.applications.candidates(min(top, max(left, 0)))
        if not ids:
            console.print("Nothing to start (give job ids, or --top N).")
        if live and ids and not services.settings.submit.enabled:
            console.print("[yellow]Live attempts start, but nothing can be submitted while "
                          "\\[submit] enabled = false (data/preferences.toml).[/]")  # fmt: skip
        for job_id in ids:
            mode = "live" if live else "dry_run"
            app = await driver.start(services, graph, job_id, mode, http=http)
            _print_app_line(app)
        if ids:
            console.print("[dim]Next: `uv run jobhunt pending`, then `review` / `approve` / "
                          "`reject` <#>[/]")  # fmt: skip

    _app_runner(run)


@app.command()
def pending() -> None:
    """Application threads waiting for your decision (read from the database)."""
    services = default_services()
    rows = services.applications.listing(stages=("waiting",))
    table = Table("#", "waiting for", "since", "fit", "title", "company", "location")
    for a in rows:
        table.add_row(
            str(a["id"]), a["waiting_kind"], (a["waiting_since"] or "")[:16],
            "-" if a["fit_score"] is None else str(a["fit_score"]),
            a["title"], a["company"], a["location"],
        )  # fmt: skip
    console.print(table)
    if not rows:
        console.print("Nothing waiting. Start some with `uv run jobhunt apply --top 3`.")


@app.command()
def review(
    app_id: Annotated[int, typer.Argument(help="Application number (#).")],
    open_shot: Annotated[
        bool, typer.Option("--open", help="Open the filled form's screenshot.")
    ] = False,
) -> None:
    """Show what a paused application is waiting for."""
    from jobhunt.apply import driver

    async def run(services, graph, http):
        app = services.applications.get(app_id)
        payload = await driver.waiting_payload(graph, app)
        _print_payload(app, payload)
        shot = (payload.get("packet") or {}).get("form", {}).get("screenshot")
        if open_shot and shot:
            import os

            os.startfile(services.settings.paths.root / shot)  # noqa: S606 - Windows viewer

    _app_runner(run)


def _decide(app_id: int, decision: str, note: str, yes: bool, submit: bool = False) -> None:
    from jobhunt.apply import driver

    async def run(services, graph, http):
        app = services.applications.get(app_id)
        payload = await driver.waiting_payload(graph, app)
        _print_payload(app, payload)
        live = payload.get("kind") == "approve" and payload["packet"]["mode"] == "live"
        if decision == "approve" and live and not submit:
            console.print(
                f"\n[red]This is a LIVE application: approving it SUBMITS it.[/] Use "
                f"`jobhunt approve {app_id} --submit`, or `jobhunt reject {app_id}`."
            )
            raise typer.Exit(1)
        if decision == "approve" and live:
            company = payload["packet"]["job"]["company"] or ""
            console.print(f"\n[bold red]SUBMIT[/] this application to [bold]{company}[/]? "
                          "It cannot be taken back.", highlight=False)  # fmt: skip
            if not yes:
                typed = typer.prompt("Type the company name to submit it (anything else cancels)")
                if typed.strip().lower() != company.strip().lower():
                    console.print("Nothing changed.")
                    return
        elif not yes and not typer.confirm(f"\n{decision.capitalize()} #{app_id}?", default=False):
            console.print("Nothing changed.")
            return
        done = await driver.decide(services, graph, app_id, decision, note, http=http,
                                   allow_submit=submit and live)  # fmt: skip
        console.print()
        _print_app_line(done)
        snap = await graph.aget_state(driver.thread_config(done))
        _print_outcome(snap.values.get("outcome"))

    _app_runner(run)


@app.command()
def approve(
    app_id: Annotated[int, typer.Argument(help="Application number (#).")],
    note: Annotated[str, typer.Option(help="Why (kept with the decision).")] = "",
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Do not ask to confirm.")] = False,
    submit: Annotated[
        bool, typer.Option("--submit", help="Approve a LIVE packet and send the application.")
    ] = False,
) -> None:
    """Approve what an application is waiting for (continue a review, or the packet).

    A live packet needs --submit: you see everything, type the company name,
    and the application is sent (M6b, ADR-030)."""
    _decide(app_id, "approve", note, yes, submit)


@app.command()
def reject(
    app_id: Annotated[int, typer.Argument(help="Application number (#).")],
    note: Annotated[str, typer.Option(help="Why (kept with the decision).")] = "",
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Do not ask to confirm.")] = False,
) -> None:
    """Reject: the application ends here."""
    _decide(app_id, "reject", note, yes)


@app.command()
def answer(
    app_id: Annotated[int, typer.Argument(help="Application number (#).")],
    set_: Annotated[
        list[str] | None,
        typer.Option("--set", help="QUESTION_ID=ANSWER (repeatable); an option number works too."),
    ] = None,
) -> None:
    """Answer the questions an application is waiting on (they are saved to your bank).

    Without --set it prompts for each. With --set it sends only those, and the
    application asks again for whatever is still missing or invalid.
    """
    from jobhunt.apply import driver

    given_cli: dict[str, str] = {}
    for pair in set_ or []:
        key, _, value = pair.partition("=")
        given_cli[key.strip()] = value.strip()

    async def run(services, graph, http):
        app = services.applications.get(app_id)
        payload = await driver.waiting_payload(graph, app)
        if payload.get("kind") != "questions":
            console.print(f"#{app_id} is waiting for your {payload.get('kind')}, not answers.")
            return
        _print_payload(app, payload)
        answers: dict[str, str] = {}
        for q in payload["questions"]:
            value = given_cli.get(q["id"])
            if value is None and given_cli:
                continue  # --set never prompts: the graph re-asks what is still missing
            if value is None:
                value = typer.prompt(f"\n{q['label']}", default=q.get("suggestion") or "")
            if q["options"] and value.isdigit() and 1 <= int(value) <= len(q["options"]):
                value = q["options"][int(value) - 1]  # "2" -> the second option
            answers[q["id"]] = value
        done = await driver.answer_questions(services, graph, app_id, answers, http=http)
        console.print()
        _print_app_line(done)

    _app_runner(run)


@app.command("continue")
def continue_cmd(
    app_id: Annotated[int, typer.Argument(help="Application number (#).")],
    submit: Annotated[
        bool,
        typer.Option("--submit", help="A live submit that stopped before its click may click."),
    ] = False,
) -> None:
    """Carry on an application that stopped on an error, from its last checkpoint."""
    from jobhunt.apply import driver

    async def run(services, graph, http):
        done = await driver.continue_(services, graph, app_id, http=http, allow_submit=submit)
        _print_app_line(done)
        snap = await graph.aget_state(driver.thread_config(done))
        _print_outcome(snap.values.get("outcome"))

    _app_runner(run)


@app.command()
def sent(
    app_id: Annotated[int, typer.Argument(help="Application number (#).")],
    answer: Annotated[str, typer.Argument(help="confirmed | not_sent")],
    note: Annotated[str, typer.Option(help="What you found (email, the site).")] = "",
) -> None:
    """Answer "did it go through?" for a submit that was clicked but not confirmed."""
    from jobhunt.apply import driver

    if answer not in ("confirmed", "not_sent"):
        console.print("[red]Answer confirmed or not_sent.[/]")
        raise typer.Exit(1)

    async def run(services, graph, http):
        _print_app_line(await driver.answer_sent(services, graph, app_id, answer, note))

    _app_runner(run)


@app.command()
def done(
    app_id: Annotated[int, typer.Argument(help="Application number (#).")],
    answer: Annotated[str, typer.Argument(help="applied | skipped")],
    note: Annotated[str, typer.Option(help="Anything worth keeping (where, when).")] = "",
) -> None:
    """You applied by hand to a job the project could not fill (or skipped it).

    "applied" is recorded like a confirmed submit: the job is never applied to again."""
    from jobhunt.apply import driver

    if answer not in ("applied", "skipped"):
        console.print("[red]Answer applied or skipped.[/]")
        raise typer.Exit(1)

    async def run(services, graph, http):
        _print_app_line(await driver.answer_handoff(services, graph, app_id, answer, note))

    _app_runner(run)


@app.command()
def attempts(limit: Annotated[int, typer.Option(help="How many.")] = 20) -> None:
    """Live submit attempts, newest first (M6b)."""
    rows = default_services().attempts.listing(limit)
    style = {"confirmed": "green", "submit_unconfirmed": "yellow", "submit_clicked": "yellow",
             "not_sent": "dim", "started": "cyan"}  # fmt: skip
    table = Table("attempt", "#", "status", "company", "title", "started", "clicked", "detail")
    for a in rows:
        s = a["status"]
        table.add_row(str(a["id"]), str(a["application_id"]), f"[{style.get(s, 'white')}]{s}[/]",
                      a["company"], a["title"][:40], (a["started_at"] or "")[:16],
                      (a["clicked_at"] or "")[:16], (a["detail"] or "")[:60])  # fmt: skip
    console.print(table)
    if not rows:
        console.print("No live attempts yet.")


@app.command()
def threads(
    all_: Annotated[bool, typer.Option("--all", help="Include finished attempts.")] = False,
) -> None:
    """Application attempts and where each one is."""
    services = default_services()
    stages = None if all_ else ("running", "waiting")
    rows = services.applications.listing(stages=stages, limit=200)
    table = Table("#", "stage", "waiting / outcome", "updated", "title", "company", "thread")
    for a in rows:
        style = STAGE_STYLE.get(a["stage"], "white")
        table.add_row(
            str(a["id"]), f"[{style}]{a['stage']}[/]",
            a["waiting_kind"] if a["stage"] == "waiting" else (a["outcome"] or ""),
            a["updated_at"][:16], a["title"], a["company"], a["thread_id"],
        )  # fmt: skip
    console.print(table)


@app.command()
def history(
    app_id: Annotated[int, typer.Argument(help="Application number (#).")],
    at: Annotated[str | None, typer.Option(help="Show the state at this checkpoint id.")] = None,
) -> None:
    """The thread's checkpoints, newest first (time travel, read-only)."""
    from jobhunt.apply import driver

    async def run(services, graph, http):
        app = services.applications.get(app_id)
        if at:
            values = await driver.state_at(graph, app, at)
            for line in values.get("events", []):
                console.print(f"  {line}", highlight=False)
            console.print_json(
                data={k: values.get(k) for k in ("review", "approval", "outcome", "packet_hash")}
            )
            return
        table = Table("step", "source", "next", "waiting", "created", "checkpoint id")
        for h in await driver.history(graph, app):
            table.add_row(
                str(h["step"]), h["source"] or "", ", ".join(h["next"]) or "(end)",
                ", ".join(h["waiting"]), (h["created_at"] or "")[:19], h["checkpoint_id"],
            )  # fmt: skip
        console.print(table)

    _app_runner(run)


@app.command("prune-threads")
def prune_threads(
    days: Annotated[
        int, typer.Option(help="Delete checkpoints of attempts ended this long ago.")
    ] = 30,
) -> None:
    """Delete old checkpoints of finished attempts (their records stay)."""
    from jobhunt.apply import driver

    async def run(services, graph, http):
        pruned = await driver.prune(services, graph, days)
        console.print(f"pruned the checkpoints of {len(pruned)} finished attempt(s)")

    _app_runner(run)


# ---------------------------------------------------------------------------
# M4: the answer bank (LangGraph Store)
# ---------------------------------------------------------------------------
# --------------------------------------------------------------------------
# The tracker (M8): replies about your applications, from Gmail
# --------------------------------------------------------------------------
CATEGORY_STYLE = {"confirmation": "cyan", "rejection": "red", "interview": "green",
                  "assessment": "yellow", "offer": "bold green", "recruiter": "dim",
                  "other": "white"}  # fmt: skip


@app.command()
def track(
    days: Annotated[
        int, typer.Option(help="Read this many days back instead of from the last run.")
    ] = 0,
    limit: Annotated[int, typer.Option(help="At most this many messages.")] = 0,
    llm: Annotated[bool, typer.Option(help="Sort job-related mail with the LLM.")] = True,
) -> None:
    """Read new Gmail, sort the replies about your applications, match them (M8)."""
    from jobhunt.core.context import AppContext
    from jobhunt.core.gmail import GmailUnavailable
    from jobhunt.core.tracing import traced
    from jobhunt.tracker.graph import graph

    services = default_services()
    s = services.settings
    if services.gmail is None:
        console.print("[red]no Gmail token:[/] set \\[gmail] token_path in data/preferences.toml")
        raise typer.Exit(1)
    inputs: dict = {"llm": llm and s.tracker.llm}
    if days:
        inputs["days"] = days
    if limit:
        inputs["limit"] = limit

    async def run() -> dict:
        summary: dict = {}
        # LEARN: "updates" and "custom" at once (chapter 15): every classify
        # batch's update arrives as soon as THAT batch finishes, not when all do.
        async for mode, chunk in graph.astream(
            inputs,
            context=AppContext(services=services),
            config={"max_concurrency": s.tracker.max_concurrency},
            stream_mode=["updates", "custom"],
        ):
            if mode == "custom":
                if chunk["step"] == "fetched":
                    console.print(f"read {chunk['new']} new message(s)")
                elif chunk["step"] == "screened":
                    console.print(f"{chunk['ignored']} not about an application; "
                                  f"{chunk['to_sort']} to sort")  # fmt: skip
                continue
            for node, update in chunk.items():
                for r in (update or {}).get("sorted", []):
                    cat = r.get("category") or r["status"]
                    style = CATEGORY_STYLE.get(cat, "yellow")
                    console.print(f"  [{style}]{cat:<13}[/] {r['id']}"
                                  + (f"  [dim]{r['why']}[/]" if r.get("why") else ""),
                                  highlight=False)  # fmt: skip
                if node == "finish":
                    summary = update["summary"]
        return summary

    try:
        with traced(s, tags=["tracker"]):
            summary = asyncio.run(run())
    except GmailUnavailable as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from exc
    sorted_ = ", ".join(f"{n} {c}" for c, n in sorted(summary["sorted"].items())) or "none"
    console.print(
        f"\n[bold]{summary['fetched']} new[/]: {summary['ignored']} ignored, sorted: {sorted_}"
        f"; {summary['unclassified']} unsorted, {summary['still_pending']} waiting. "
        f"Matched to an application: [bold]{summary['matched']}[/]."
    )
    for m in summary["moved"]:
        console.print(f"  {m['job_id']} → [bold]{m['stage']}[/]", highlight=False)
    if summary["unmatched"]:
        n = len(summary["unmatched"])
        console.print(f"[yellow]{n} not matched[/]: `jobhunt mail list --unmatched`, "
                      "then `jobhunt mail link <mail> <job>`")  # fmt: skip
    if not summary["llm"]:
        console.print("[dim]LLM off: job-related mail waits, unsorted.[/]")


mail_app = typer.Typer(help="Mail the tracker read about your applications (M8).")
app.add_typer(mail_app, name="mail")


@mail_app.command("list")
def mail_list(
    unmatched: Annotated[bool, typer.Option(help="Only mail not tied to a job.")] = False,
    category: Annotated[str | None, typer.Option(help="e.g. interview, rejection")] = None,
    all_: Annotated[
        bool, typer.Option("--all", help="Also ignored, waiting and unsorted.")
    ] = False,
    limit: Annotated[int, typer.Option(help="How many.")] = 30,
) -> None:
    """Sorted mail, newest first: category, company, the quote, the job it is about."""
    store = default_services().mail
    statuses = ("classified", "unclassified", "pending", "ignored") if all_ else ("classified",)
    rows = store.listing(statuses=statuses, unmatched=unmatched, category=category, limit=limit)
    table = Table("received", "mail id", "category", "company / subject", "job", show_lines=False)
    for r in rows:
        cat = r["category"] or r["status"]
        what = r["company"] or r["subject"]
        job = r["job_id"] or f"[dim]{(r['reason'] or '')[:40]}[/]"
        table.add_row(r["received_at"][:10], r["id"],
                      f"[{CATEGORY_STYLE.get(cat, 'white')}]{cat}[/]", what[:50], job)  # fmt: skip
    console.print(table)
    if not rows:
        console.print("nothing yet: `jobhunt track`")


@mail_app.command("link")
def mail_link(
    mail_id: Annotated[str, typer.Argument(help="A mail id from `jobhunt mail list`.")],
    job_id: Annotated[str, typer.Argument(help="The job it is about.")],
) -> None:
    """Tie a mail to a job yourself (the tracker could not tell which)."""
    store = default_services().mail
    try:
        row = store.get(mail_id)
    except KeyError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from exc
    if not store.job_exists(job_id):
        console.print(f"[red]no job {job_id}[/]")
        raise typer.Exit(1)
    app_id = next((c["application_id"] for c in store.candidates() if c["job_id"] == job_id), None)
    store.matched(mail_id, job_id, app_id, "you")
    from jobhunt.tracker.rules import STAGE

    stage = STAGE.get(row["category"] or "")
    moved = bool(stage) and store.advance(job_id, stage, row["received_at"], mail_id)
    console.print(f"{mail_id} → {job_id}" + (f": now [bold]{stage}[/]" if moved else ""))


@app.command()
def progress(limit: Annotated[int, typer.Option(help="How many.")] = 50) -> None:
    """Where each job you applied to stands, from its mail (M8)."""
    rows = default_services().mail.progress(limit)
    table = Table("job", "company", "title", "stage", "since", "mails", show_lines=False)
    for r in rows:
        style = CATEGORY_STYLE.get(r["stage"], "white")
        table.add_row(r["job_id"], r["company"][:28], r["title"][:40],
                      f"[{style}]{r['stage']}[/]", (r["stage_at"] or r["applied_at"] or "")[:10],
                      str(r["mails"]))  # fmt: skip
    console.print(table)
    if not rows:
        console.print("no applications sent yet")


# --------------------------------------------------------------------------
# The daily run, the console and the scheduled task (M9)
# --------------------------------------------------------------------------
@app.command()
def run(
    step: Annotated[
        list[str] | None,
        typer.Option(
            help="Only this step (repeatable): discover, triage, continue, apply, requests, track."
        ),
    ] = None,
    toast: Annotated[bool, typer.Option(help="A Windows notification at the end.")] = True,
) -> None:
    """The daily run: discover, triage, stopped applications, new ones within
    [caps], your queued decisions, the tracker (M9). Never submits.
    Exit code 1 when a step had problems (state/run_status.json)."""
    from jobhunt.core.tracing import traced
    from jobhunt.runner import RunnerBusy, run_daily

    services = default_services()
    try:
        with traced(services.settings, tags=["daily-run"]):
            status = asyncio.run(
                run_daily(services, steps=step, toast=toast,
                          emit=lambda line: console.print(line, highlight=False))
            )  # fmt: skip
    except RunnerBusy as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from exc
    waiting = ", ".join(f"{v} {k}" for k, v in sorted(status["waiting"].items())) or "nothing"
    verdict = "[green]no problems[/]" if status["ok"] else \
        f"[red]{len(status['problems'])} problem(s)[/]"  # fmt: skip
    console.print(f"\n{verdict}. Waiting for you: {waiting} (`jobhunt console`).")
    if not status["ok"]:
        raise typer.Exit(1)


@app.command("console")
def console_cmd(
    port: Annotated[int, typer.Option(help="Port (default: [console] port).")] = 0,
    open_: Annotated[bool, typer.Option("--open", help="Open it in your browser.")] = False,
) -> None:
    """The web console on http://127.0.0.1 (M9): what waits for you, decided in a browser."""
    import webbrowser

    import uvicorn

    from jobhunt.web.app import create_app

    services = default_services()
    p = port or services.settings.console.port
    url = f"http://127.0.0.1:{p}"
    console.print(f"console at [bold]{url}[/] (Ctrl+C stops it)")
    if open_:
        webbrowser.open(url)
    # LEARN: no reload and one worker: the M0 spike showed that keeps the
    # Proactor event loop on Windows, which Playwright's browser needs.
    uvicorn.run(create_app(services), host="127.0.0.1", port=p, log_level="warning")


def _remember_token_path(prefs: Path, root: Path, token: Path, current: str) -> str:
    """Point [gmail] token_path at `token` in data/preferences.toml if it is unset.

    Returns what happened: "kept", "added" or "differs" (left for you to edit).
    """
    from jobhunt.core.services import gmail_token
    from jobhunt.core.settings import load_settings

    if current and gmail_token(load_settings(root)).resolve() == token.resolve():
        return "kept"
    text = prefs.read_text(encoding="utf-8") if prefs.exists() else ""
    if current or any(line.strip() == "[gmail]" for line in text.splitlines()):
        return "differs"
    try:
        value = token.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        value = token.resolve().as_posix()
    # LEARN: appending a whole table keeps every comment in the file; a TOML
    # library that rewrites the file would be needed to edit one in place.
    sep = "" if not text or text.endswith("\n") else "\n"
    prefs.write_text(f'{text}{sep}\n[gmail]\ntoken_path = "{value}"\n', encoding="utf-8")
    return "added"


@app.command("gmail-login")
def gmail_login(
    client: Annotated[
        Path | None,
        typer.Option(
            help="The OAuth client JSON you downloaded (Desktop app). "
            "Default: data/gmail_client.json."
        ),  # fmt: skip
    ] = None,
    token: Annotated[
        Path | None, typer.Option(help="Where to save the token. Default: data/gmail_token.json.")
    ] = None,
    browser: Annotated[
        bool, typer.Option(help="Open the consent page (--no-browser prints the link).")
    ] = True,
) -> None:
    """Create jobhunt's own Gmail token: read-only, one consent in your browser."""
    from rich.markup import escape

    from jobhunt.core.gmail import GmailReader, GmailUnavailable, login
    from jobhunt.core.settings import load_settings

    settings = load_settings()
    paths = settings.paths
    client = client or paths.data / "gmail_client.json"
    token = token or paths.data / "gmail_token.json"
    console.print(
        "Google's consent page opens in your browser. Pick the account that gets your "
        "job mail and allow [b]read[/] access only. Waiting up to 5 minutes...",
        highlight=False,
    )
    try:
        result = login(client, token, open_browser=browser)
    except GmailUnavailable as exc:
        console.print(f"[red]{escape(str(exc))}[/]", highlight=False)
        raise typer.Exit(1) from exc
    console.print(f"[green]saved[/] {escape(str(token))}  (scope: gmail.readonly)",
                  highlight=False)  # fmt: skip
    if not result["refresh"]:
        console.print("[yellow]no refresh token came back: the token stops working in an "
                      "hour.[/] Remove jobhunt's access at myaccount.google.com/permissions "
                      "and run this again.")  # fmt: skip
    ok, detail = GmailReader(token).health()
    console.print(f"{_status(ok)} {escape(detail)}")
    done = _remember_token_path(paths.data / "preferences.toml", paths.root, token,
                                settings.gmail.token_path)  # fmt: skip
    if done == "added":
        console.print("[green]set[/] \\[gmail] token_path in data/preferences.toml")
    elif done == "differs":
        console.print(f"[yellow]\\[gmail] token_path is set elsewhere:[/] change it to "
                      f"{escape(repr(token.as_posix()))} in data/preferences.toml "
                      "to use this token.")  # fmt: skip
    if not ok:
        raise typer.Exit(1)


@app.command()
def schedule(
    at: Annotated[str, typer.Option(help="Time of day, HH:MM.")] = "09:30",
    name: Annotated[str, typer.Option(help="Task name.")] = "jobhunt-daily",
    install: Annotated[bool, typer.Option(help="Create (or replace) the task now.")] = False,
    remove: Annotated[bool, typer.Option(help="Delete the task.")] = False,
) -> None:
    """The Windows scheduled task for the daily run: shows the command, or runs it."""
    import subprocess

    root = default_services().settings.paths.root
    script = root / "scripts" / "jobhunt_daily.cmd"
    create = ["schtasks", "/Create", "/TN", name, "/SC", "DAILY", "/ST", at, "/IT", "/F",
              "/TR", f'"{script}"']  # fmt: skip
    delete = ["schtasks", "/Delete", "/TN", name, "/F"]
    if remove or install:
        done = subprocess.run(delete if remove else create, capture_output=True, text=True,  # noqa: S603
                              check=False)  # fmt: skip
        console.print((done.stdout or done.stderr).strip(), highlight=False)
        raise typer.Exit(done.returncode)
    console.print("The daily run as a Windows scheduled task. Run this once (PowerShell):\n")
    console.print(" ".join(create), highlight=False, soft_wrap=True)
    console.print(
        "\n[dim]/IT: it runs only while you are logged on (the automation Chrome and the "
        "notification need your session). It runs scripts/jobhunt_daily.cmd: the project's "
        ".venv, UTF-8, a log per day in state/logs.[/]\n"
        "[yellow]First switch the old pipeline's task off[/] (it drives the same Chrome):\n"
        "  schtasks /Change /TN jobhunt-naukri-daily /DISABLE",
        highlight=False,
    )


answers_app = typer.Typer(help="Your bank of screening-question answers (the Store).")
app.add_typer(answers_app, name="answers")


def _bank_runner(fn):
    from jobhunt.answers.nodes import bank_namespace
    from jobhunt.apply.driver import open_store

    services = default_services()

    async def go():
        async with open_store(services) as store:
            return await fn(store, bank_namespace(services))

    return asyncio.run(go())


@answers_app.command("list")
def answers_list(
    search: Annotated[str | None, typer.Option(help="Find by meaning, e.g. 'notice'.")] = None,
    limit: Annotated[int, typer.Option(help="How many to show.")] = 50,
) -> None:
    """Saved answers (searched by meaning with --search)."""
    from jobhunt.answers import bank

    async def run(store, ns):
        table = Table("key", "question", "answer", "from", "score" if search else "saved")
        for item in await bank.all_items(store, ns, query=search, limit=limit):
            v = item.value
            answer = "; ".join(v["answer"]) if isinstance(v["answer"], list) else str(v["answer"])
            last = f"{item.score:.2f}" if search else v.get("saved_at", "")[:10]
            table.add_row(item.key, v["question"], answer[:60], v.get("source", ""), last)
        console.print(table)
        console.print(f"[dim]namespace {ns}[/]")

    _bank_runner(run)


@answers_app.command("add")
def answers_add(
    question: Annotated[str, typer.Argument(help="The question, as forms ask it.")],
    text: Annotated[str, typer.Argument(help="Your answer.")],
) -> None:
    """Save (or replace) your answer to a question."""
    from jobhunt.answers import bank

    async def run(store, ns):
        key = await bank.save(store, ns, question, text, source="you (cli)")
        console.print(f"saved as {key}")

    _bank_runner(run)


@answers_app.command("delete")
def answers_delete(key: Annotated[str, typer.Argument(help="Key from `answers list`.")]) -> None:
    """Delete a saved answer."""

    async def run(store, ns):
        await store.adelete(ns, key)
        console.print(f"deleted {key}")

    _bank_runner(run)


@answers_app.command("import")
def answers_import(
    path: Annotated[Path, typer.Argument(help='A JSON object {"question": "answer", ...}.')],
) -> None:
    """Import question -> answer pairs (keys starting with "_" are skipped)."""
    import json

    from jobhunt.answers import bank

    pairs = json.loads(path.read_text(encoding="utf-8"))

    async def run(store, ns):
        n = 0
        for question, value in pairs.items():
            if question.startswith("_") or not isinstance(value, str) or not value.strip():
                continue
            await bank.save(store, ns, question, value.strip(), source=f"imported:{path.name}")
            n += 1
        console.print(f"imported {n} answers from {path.name}")

    _bank_runner(run)


@answers_app.command("reindex")
def answers_reindex() -> None:
    """Copy answers saved under another embedding model into the current one."""
    from jobhunt.answers import bank

    async def run(store, ns):
        moved = 0
        for other in await store.alist_namespaces(prefix=("answers",)):
            if tuple(other) == tuple(ns):
                continue
            for item in await store.asearch(tuple(other), limit=10_000):
                v = item.value
                await bank.save(store, ns, v["question"], v["answer"], v.get("source", ""))
                moved += 1
        console.print(f"re-embedded {moved} answers into {ns}")

    _bank_runner(run)


@app.command()
def boards() -> None:
    """Show every job board with its last status and failure streak."""
    table = Table("ats", "board", "origin", "status", "last result", "fails", "checked")
    for b in default_services().jobs.boards_overview():
        style = STATUS_STYLE.get(b["last_status"] or "", "white")
        table.add_row(
            b["ats"],
            b["token"],
            b["origin"],
            b["status"],
            f"[{style}]{b['last_status'] or '-'}[/]",
            str(b["fail_streak"]),
            (b["last_checked"] or "-")[:16],
        )
    console.print(table)


@app.command()
def diagrams() -> None:
    """Write Mermaid diagrams of every graph to docs/graphs/ (offline; no network)."""
    import importlib

    out_dir = default_services().settings.paths.root / "docs" / "graphs"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, target in DIAGRAM_GRAPHS.items():
        module, attr = target.split(":")
        graph = getattr(importlib.import_module(module), attr)
        # LEARN: get_graph() inspects the compiled graph's nodes and edges;
        # draw_mermaid() renders text locally (draw_mermaid_png would call an
        # external web service, so we avoid it).
        views = [(name, graph.get_graph().draw_mermaid())]
        if name in DIAGRAM_XRAY:
            # LEARN: xray=1 draws each subgraph node's own nodes inside it.
            # Inner node ids come out as "answers\3asave" (an escaped ':'),
            # which some Mermaid renderers reject; "answers__save" is safe.
            xray = graph.get_graph(xray=1).draw_mermaid().replace("\\3a", "__")
            views.append((f"{name}_xray", xray))
        for title, mermaid in views:
            path = out_dir / f"{title}.md"
            path.write_text(
                f"# Graph: `{title}`\n\n```mermaid\n{mermaid}```\n", encoding="utf-8", newline="\n"
            )
            console.print(f"wrote {path.relative_to(out_dir.parent.parent)}")


if __name__ == "__main__":
    app()
