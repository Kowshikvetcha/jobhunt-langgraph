---
type: library
tags: [jobhunt/library, jobhunt/cli]
source: pyproject.toml, uv.lock, src/jobhunt/cli.py
milestone: M0
aliases: [typer, Typer]
---

# lib-typer

> **Builds the `jobhunt` command from type-annotated functions. `[project.scripts] jobhunt = "jobhunt.cli:app"` points at the Typer app.**

## Version
- `typer>=0.15` (runtime); locked **0.29.3**.

## Why
- No ADR covers it. It is the CLI layer from M0 (the `--- CLI ---` block in `pyproject.toml`). Options are type hints, and help text comes from docstrings.

## Where it is used
- [[cli]]: `typer.Typer(help=..., no_args_is_help=True)` with about 39 `@app.command()` functions. Some use explicit names (`"eval"`, `"eval-triage"`, `"console"`). The `mail` and `answers` sub-apps are attached with `app.add_typer`.
- Parameters: `Annotated[int, typer.Option(help=...)]` and `typer.Argument`. Errors end with `raise typer.Exit(1)`.
- [[Test suite#test_gmail_login.py]] drives the command with `typer.testing.CliRunner`.

## Gotchas
- Windows consoles default to a legacy code page. `cli.py` reconfigures stdout/stderr to UTF-8, and the scheduled task sets `PYTHONUTF8=1` ([[script-jobhunt-daily-cmd]]).
- Heavy imports (graphs, Playwright, uvicorn) happen inside each command, so `jobhunt --help` stays fast.

## Related
- [[CLI reference]]
- [[lib-rich]]
- [[runner]]
- [[lib-hatchling]]
