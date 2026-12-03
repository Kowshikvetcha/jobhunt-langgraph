---
type: adr
tags: [jobhunt/adr, jobhunt/foundations]
source: docs/decisions/ADR-004-own-environment.md
milestone: M0
aliases: [ADR-004, "ADR 004", Own environment decision]
---

# ADR-004: uv, a project-owned Python, and project-owned environment variables

> **uv with a uv-managed CPython 3.12 and a locked `.venv`; every command via `uv run`; `activate_project_env` loads `.env` and drops inherited provider/tracing variables.**

## Status
Accepted · **M0** · 2026-11-29

## Context
- The previous project ran on a Python bundled with another tool and broke when that tool's `PYTHONPATH`/`PYTHONHOME` leaked in.
- The development machine has machine-wide variables (for example a provider base URL) that LangChain provider SDKs read silently.
- The owner's requirement: use the project's own environment, not the system's.

## Decision
- **Python:** uv with `python-preference = "only-managed"`, a uv-managed CPython 3.12 (`.python-version`, `[tool.uv]`), `uv.lock` pinning every package; all commands and pre-commit hooks through `uv run`.
- **Env vars:** `core/env.py::activate_project_env` runs before any provider client is created; it loads `.env` and removes inherited `OPENAI_*`, `ANTHROPIC_*`, `LANGSMITH_*`, `LANGCHAIN_*`, `JOBHUNT_*` and other provider prefixes that `.env` does not set.

## Alternatives considered
| Option | Verdict |
|---|---|
| System Python + venv | the venv still depends on whatever Python is installed system-wide |
| **uv, only-managed Python** (chosen) | uv downloads its own CPython; lockfile pins everything |
| Conda / Docker | heavier; Docker complicates attaching to the desktop Chrome |
| Trust `os.environ` | any machine-wide key or URL changes behaviour invisibly |
| **Isolate env vars** (chosen) | `.env` wins; inherited prefixes dropped |

## Consequences / trade-offs
- `jobhunt doctor` shows the interpreter (must be inside `.venv`, on a uv-managed Python) and the *names* of removed variables.
- Python 3.12 rather than 3.13/3.14: `langchain` 1.5 and `langgraph dev` need ≥ 3.11; LangGraph lists 3.10–3.13.
- `[tool.uv] link-mode = "copy"` because the uv cache and the repo sit on different drives.

## Where in the code
- [[core-env]] — `activate_project_env`
- [[cli]] — `doctor` reports the interpreter and removed variables
- [[config-pyproject]] — `[tool.uv]` settings
- [[env-file]] — the project's own `.env`
- [[Test suite#test_core.py]] — `test_env_keeps_project_values_and_drops_inherited`

## Concepts
- [[Env isolation]] — the idea
- [[Dependency injection]] — config reaches code explicitly, not via the process environment

## Related ADRs
- [[ADR-007-tracing]] — env isolation is what keeps `LANGSMITH_TRACING` off
- [[ADR-006-personal-data]] — `.env` is gitignored

## Related
- [[Decisions MOC]]
- [[Ch02-tooling]]
- [[lib-uv]]
- [[Tech stack]]
- [[Runbook - first-time setup]]
