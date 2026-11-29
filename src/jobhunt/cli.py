"""The `jobhunt` command line (Typer + Rich).

M0 commands: doctor, hello, budget, diagrams. Later milestones add discover,
triage, apply, pending, approve, ...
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
}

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
        "data/private_values.txt, then run `uv run jobhunt doctor`."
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

    # --- automation Chrome (used from M6) ---
    with socket.socket() as sock:
        sock.settimeout(0.3)
        cdp_up = sock.connect_ex(("127.0.0.1", 9222)) == 0
    table.add_row(
        "chrome cdp :9222",
        _status(cdp_up or None),
        "reachable" if cdp_up else "not running (needed from M6)",
    )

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
        mermaid = graph.get_graph().draw_mermaid()
        path = out_dir / f"{name}.md"
        path.write_text(f"# Graph: `{name}`\n\n```mermaid\n{mermaid}```\n", encoding="utf-8")
        console.print(f"wrote {path.relative_to(out_dir.parent.parent)}")


if __name__ == "__main__":
    app()
