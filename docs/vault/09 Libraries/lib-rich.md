---
type: library
tags: [jobhunt/library, jobhunt/cli]
source: pyproject.toml, uv.lock, src/jobhunt/cli.py
milestone: M0
aliases: [rich]
---

# lib-rich

> **Terminal output for the CLI: coloured status markup and tables (doctor, budget, jobs, review packets).**

## Version
- `rich>=13.9` (runtime); locked **15.0.0**.

## Where it is used
- [[cli]] only. It uses one module-level `Console()` and `Table(...)` (about 16 tables: `jobhunt doctor`, `budget`, `jobs`, `show`, review/answers packets). Markup looks like `[green]ok[/]` / `[red]FAIL[/]` (the `_status` helper).
- `rich.markup.escape` escapes untrusted text before printing.

## Why
- No ADR. It was picked with Typer at M0 for readable tables.

## Gotchas
- Job titles, subjects and page text can contain `[...]`, which Rich reads as markup. Escape them before printing.
- UTF-8 output is forced in `cli.py` for characters like the em dash.

## Related
- [[lib-typer]]
- [[CLI reference]]
- [[CLI reference#jobhunt doctor]]
- [[Tech stack]]
