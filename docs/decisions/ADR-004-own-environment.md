# ADR-004: uv, a project-owned Python, and project-owned environment variables

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0

## Context
The previous project ran on a Python bundled with another local tool and broke
when that tool's `PYTHONPATH`/`PYTHONHOME` leaked in. The development machine also
has machine-wide variables such as `ANTHROPIC_BASE_URL` that LangChain provider
SDKs read silently. Requirement from the owner: *use the project's own
environment, not the system's.*

## Options considered
1. **System Python + venv** — the venv would still depend on whichever Python is installed system-wide.
2. **uv with `python-preference = "only-managed"`** — uv downloads its own CPython
   and builds `.venv` on it; `uv.lock` pins every package.
3. **Conda/Docker** — heavier; Docker would also complicate attaching to the desktop Chrome.

For environment variables:
1. **Trust os.environ** — any machine-wide key/URL changes behaviour invisibly.
2. **Isolate**: load `.env`, and drop inherited variables with provider/tracing prefixes that `.env` doesn't set.

## Decision
uv with a uv-managed CPython 3.12 (`.python-version`, `[tool.uv]`), all commands
via `uv run`, pre-commit hooks via `uv run`. `core/env.py::activate_project_env`
runs before any provider client is created and isolates `OPENAI_*`,
`ANTHROPIC_*`, `LANGSMITH_*`, `LANGCHAIN_*`, `JOBHUNT_*` and other provider prefixes.

## Consequences
- `jobhunt doctor` shows the interpreter (must be inside `.venv`, built on a uv-managed Python) and the names of removed inherited variables.
- Python 3.12, not 3.13/3.14: `langchain` 1.5 needs ≥3.11, `langgraph dev` needs ≥3.11, and LangGraph's classifiers list 3.10–3.13.
- `[tool.uv] link-mode = "copy"`: the uv cache and the repo are on different drives.

## Links
- https://docs.astral.sh/uv/
- `pyproject.toml`, `.python-version`, `src/jobhunt/core/env.py`, `tests/test_core.py::test_env_keeps_project_values_and_drops_inherited`
