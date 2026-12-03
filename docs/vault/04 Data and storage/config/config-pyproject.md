---
type: config
tags: [jobhunt/config, jobhunt/tooling]
source: pyproject.toml, uv.lock
milestone: M0
aliases: [pyproject.toml]
---

# config-pyproject

> **`pyproject.toml` — package metadata, dependencies, the `jobhunt` command, and tool settings for uv, pytest and ruff.**

## [project]

- `name = "jobhunt"`, `version = "0.1.0"`, MIT, `requires-python = ">=3.12,<3.14"`.
- `[project.scripts]` `jobhunt = "jobhunt.cli:app"` → the Typer app in [[cli]].

### Runtime dependencies (grouped as in the file)

| Group | Packages |
|---|---|
| LangGraph / LangChain | [[lib-langgraph]] (`>=1.2,<1.3`), [[lib-langchain]] (`>=1.5,<1.6`), [[lib-langchain-openai]], [[lib-langgraph-checkpoint-sqlite]], [[lib-langsmith]] |
| config, validation | [[lib-pydantic]], [[lib-pydantic-settings]] |
| CLI | [[lib-typer]], [[lib-rich]] |
| browser + local web | [[lib-playwright]], [[lib-fastapi]], [[lib-uvicorn]], [[lib-httpx]] |
| Gmail | [[lib-google-api-python-client]], [[lib-google-auth-oauthlib]] |
| web console | [[lib-jinja2]], [[lib-python-multipart]] |

### Dev group (`[dependency-groups] dev`)

[[lib-pytest]], [[lib-pytest-asyncio]], [[lib-ruff]], [[lib-pre-commit]], [[lib-langgraph-cli]] (`[inmem]`).
Exact resolved versions are pinned in `uv.lock`.

## Tool sections

| Section | Settings | Why |
|---|---|---|
| `[tool.uv]` | `python-preference = "only-managed"`, `link-mode = "copy"` | own uv-managed CPython, never system Python ([[ADR-004-own-environment]]); cache and repo on different drives |
| `[build-system]` | [[lib-hatchling]] | wheel packages `src/jobhunt` |
| `[tool.pytest.ini_options]` | `testpaths = ["tests"]`, `asyncio_mode = "auto"`, marker `live`, `addopts = "-m 'not live'"` | async tests without decorators; live tests opt-in ([[Live tests]]) |
| `[tool.ruff]` | line length 100, `py312`, rules E F I B UP SIM ASYNC; `*.md` excluded; spikes ignore ASYNC | style + async-blocking checks |

## Related

- [[lib-uv]]
- [[Tech stack]]
- [[Test suite]]
- [[Pre-commit and PII guard]]
- [[Ch02-tooling]]
- [[Libraries MOC]]
