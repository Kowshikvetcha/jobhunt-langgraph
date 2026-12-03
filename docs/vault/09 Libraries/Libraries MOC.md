---
type: moc
tags: [jobhunt/moc, jobhunt/library]
source: pyproject.toml, uv.lock, .python-version
aliases: [Libraries, Dependencies, Third-party libraries]
---

# Libraries MOC

> **Every library and platform piece jobhunt runs on: what it does here, the range in `pyproject.toml`, the version locked in `uv.lock`, and which modules use it.**

## Runtime, dev and build groups

| Group | Declared in | Installed by | Members |
|---|---|---|---|
| Runtime | `[project] dependencies` | `uv sync` | 17 packages, LangGraph to `google-auth-oauthlib` |
| Dev | `[dependency-groups] dev` | `uv sync` (uv installs the `dev` group by default) | pytest, pytest-asyncio, ruff, pre-commit, `langgraph-cli[inmem]` |
| Build | `[build-system] requires` | the build frontend (not in `uv.lock`) | hatchling |

The interpreter is a uv-managed CPython 3.12 (`.python-version`, `requires-python = ">=3.12,<3.14"`). Some packages the code imports directly are **not declared**. They arrive with a declared one: `langchain-core` (with langchain), `python-dotenv` (with pydantic-settings), `sqlite-vec` and `aiosqlite` (with langgraph-checkpoint-sqlite), `openai` (with langchain-openai), `starlette` (with fastapi). See [[config-pyproject]].

## By role

| Role | Note | One line |
|---|---|---|
| LangGraph / LLM | [[lib-langgraph]] | The graph runtime: state, nodes, Send, retries, cache, interrupts |
| | [[lib-langchain]] | `init_chat_model`, `create_agent` + middleware, messages, usage callbacks |
| | [[lib-langchain-openai]] | The OpenAI provider package, loaded by `init_chat_model("openai:...")` |
| | [[lib-openai-models]] | Which OpenAI models sit behind the `fast` / `smart` / `judge` / `embeddings` roles |
| | [[lib-langgraph-checkpoint-sqlite]] | `AsyncSqliteSaver` (checkpoints) and `AsyncSqliteStore` (answer bank) |
| | [[lib-langsmith]] | Anonymised tracing and the evaluation harness (`aevaluate`) |
| | [[lib-langgraph-cli]] | `langgraph dev`: local Agent Server for Studio (dev only) |
| Data / validation | [[lib-pydantic]] | Settings models, structured-output schemas, interrupt resume schemas |
| | [[lib-pydantic-settings]] | Declared; in practice it brings `python-dotenv`, used by `core/env.py` |
| | [[lib-sqlite]] | SQLite itself: WAL, numbered migrations, partial unique indexes |
| CLI / terminal | [[lib-typer]] | The `jobhunt` command and its sub-apps |
| | [[lib-rich]] | Tables and coloured status in the terminal |
| Web console | [[lib-fastapi]] | The local console app (routes, middleware, SSE) |
| | [[lib-uvicorn]] | Serves the console: one worker, no reload |
| | [[lib-jinja2]] | Autoescaped HTML templates and macros |
| | [[lib-python-multipart]] | Lets FastAPI parse the console's form posts |
| HTTP | [[lib-httpx]] | One async client for every board API and feed |
| Browser | [[lib-playwright]] | Form filling, Naukri scans, résumé PDFs |
| | [[lib-chrome-cdp]] | Your automation Chrome over the DevTools Protocol (attach mode) |
| Google / Gmail | [[lib-google-api-python-client]] | Gmail API: security codes and the tracker |
| | [[lib-google-auth-oauthlib]] | `jobhunt gmail-login`: the installed-app OAuth flow |
| Testing / tooling | [[lib-pytest]] | The offline suite plus `-m live` |
| | [[lib-pytest-asyncio]] | `asyncio_mode = "auto"`: plain `async def test_...` |
| | [[lib-ruff]] | Lint + format, run by pre-commit |
| | [[lib-pre-commit]] | Hooks: PII guard, ruff check, ruff format |
| Build / environment | [[lib-uv]] | Project-owned Python, lockfile, `uv run` |
| | [[lib-hatchling]] | Build backend that turns `src/jobhunt` into the installed package |
| Runtime / platform | [[lib-python-stdlib]] | asyncio, sqlite3, tomllib, hashlib, zlib, msvcrt and friends |

## How the layers stack

```mermaid
flowchart TB
  CLI["typer + rich (cli)"] --> G
  WEB["fastapi + uvicorn + jinja2 (console)"] --> G
  G["langgraph graphs"] --> LC["langchain / langchain-core"]
  LC --> OAI["langchain-openai -> OpenAI models"]
  G --> CK["langgraph-checkpoint-sqlite"]
  CK --> SQL["SQLite (+ sqlite-vec)"]
  G --> NET["httpx (boards)"]
  G --> PW["playwright -> Chrome (launch / CDP attach)"]
  G --> GM["google-api-python-client (Gmail)"]
  G -.traces/evals.-> LS["langsmith"]
```

## Related
- [[Tech stack]]
- [[config-pyproject]]
- [[Ch02-tooling]]
- [[ADR-004-own-environment]]
- [[ADR-005-async-first]]
- [[Repository layout]]
- [[Test suite]]
- [[Home]]
