---
type: library
tags: [jobhunt/library, jobhunt/tooling]
source: pyproject.toml, uv.lock, .python-version
milestone: M0
aliases: [uv, uv.lock]
---

# lib-uv

> **Astral's Python package and project manager. It downloads the project's own CPython, builds `.venv` from `uv.lock`, and runs every command (`uv run ...`).**

## Version
- uv itself is not pinned in the repo. `uv.lock` (format `version = 1`, `revision = 3`) pins every package for `requires-python = ">=3.12, <3.14"`. `.python-version` is `3.12`.

## Configuration (`[tool.uv]`)
- `python-preference = "only-managed"`: the venv is built on a uv-downloaded CPython, never a system Python.
- `link-mode = "copy"`: the uv cache (C:) and the repo (E:) are on different drives, so files are copied instead of hard-linked.

## Why
- [[ADR-004-own-environment]]: a previous project broke when another tool's `PYTHONPATH`/`PYTHONHOME` leaked in. Python 3.12 was picked because langchain 1.5 and `langgraph dev` need at least 3.11.

## Everyday commands
- `uv sync` (creates `.venv` with the dev group), `uv run jobhunt ...`, `uv run pytest`, `uv run langgraph dev`, `uv run pre-commit install`.
- `uv add langchain-<provider>` when a model role moves to another provider. `jobhunt doctor` prints that hint.
- The scheduled task calls `.venv\Scripts\jobhunt.exe` directly ([[script-jobhunt-daily-cmd]]).

## Related
- [[Env isolation]]
- [[config-pyproject]]
- [[lib-hatchling]]
- [[Runbook - first-time setup]]
- [[Ch02-tooling]]
