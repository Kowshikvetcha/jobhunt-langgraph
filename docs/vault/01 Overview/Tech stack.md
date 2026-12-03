---
type: overview
tags: [jobhunt/overview, jobhunt/library]
source: pyproject.toml, uv.lock, config/models.toml, langgraph.json
aliases: [Stack, Dependencies, Technologies]
---

# Tech stack

> **Python 3.12 on a uv-managed interpreter; LangGraph 1.2 + LangChain 1.5 for the graphs and the one agent; SQLite for everything stored; Playwright driving Chrome; FastAPI + Jinja2 for a local console; Typer + Rich for the CLI.**

## Runtime dependencies (`pyproject.toml`)

| Area | Package (constraint) | Used for | Note |
|---|---|---|---|
| Graphs | `langgraph>=1.2,<1.3` | `StateGraph`, `Send`, policies, interrupts, Store, cache | [[lib-langgraph]] |
| LLM layer | `langchain>=1.5,<1.6` | `init_chat_model`, `create_agent`, middleware, `ToolStrategy` | [[lib-langchain]] |
| Provider | `langchain-openai>=1.0` | the default provider for every role | [[lib-langchain-openai]], [[lib-openai-models]] |
| Persistence | `langgraph-checkpoint-sqlite>=3.1` | `AsyncSqliteSaver`, `AsyncSqliteStore`, `SqliteCache` | [[lib-langgraph-checkpoint-sqlite]] |
| Observability / evals | `langsmith>=0.4` | anonymised tracing, `aevaluate` | [[lib-langsmith]] |
| Config | `pydantic>=2.9`, `pydantic-settings>=2.6` | settings models, structured output schemas, resume validation | [[lib-pydantic]], [[lib-pydantic-settings]] |
| CLI | `typer>=0.15`, `rich>=13.9` | `jobhunt` commands, tables and colours | [[lib-typer]], [[lib-rich]] |
| Browser | `playwright>=1.50` | filling forms, Naukri, PDFs (installed Chrome via channel or CDP attach) | [[lib-playwright]], [[lib-chrome-cdp]] |
| Web | `fastapi>=0.115`, `uvicorn>=0.34`, `jinja2>=3.1`, `python-multipart>=0.0.20` | the local console | [[lib-fastapi]], [[lib-uvicorn]], [[lib-jinja2]], [[lib-python-multipart]] |
| HTTP | `httpx>=0.28` | board/feed fetching with throttle + cache | [[lib-httpx]] |
| Gmail | `google-api-python-client>=2.150`, `google-auth-oauthlib>=1.2` | security codes, the tracker, `gmail-login` | [[lib-google-api-python-client]], [[lib-google-auth-oauthlib]] |

Plus SQLite itself (and the `sqlite-vec` extension for the Store's vector search, checked by `jobhunt doctor`) — [[lib-sqlite]] — and the standard library ([[lib-python-stdlib]]).

## Development dependencies

| Package | Used for | Note |
|---|---|---|
| `pytest>=8.3`, `pytest-asyncio>=0.25` | the offline suite (`asyncio_mode = "auto"`), `-m live` marker | [[lib-pytest]], [[lib-pytest-asyncio]] |
| `ruff>=0.9` | lint + format (line length 100, `E F I B UP SIM ASYNC`) | [[lib-ruff]] |
| `pre-commit>=4.0` | runs the PII guard on every commit | [[lib-pre-commit]] |
| `langgraph-cli[inmem]>=0.4` | `langgraph dev` / Studio | [[lib-langgraph-cli]] |

Build backend: `hatchling` (wheel = `src/jobhunt`) — [[lib-hatchling]]. Environment and lockfile: `uv` (`python-preference = "only-managed"`, `link-mode = "copy"` because cache and repo are on different drives) — [[lib-uv]], [[ADR-004-own-environment]].

## Models

Nodes ask for a **role**, never a model name ([[Model roles]], [[init_chat_model]], [[ADR-003-model-roles]]). Defaults in `config/models.toml` (overridable in gitignored `data/models.toml`):

| Role | Used by | Default provider |
|---|---|---|
| `fast` | fit assessment, answer proposals, mail sorting, the form agent (`[form_agent] role`) | OpenAI |
| `smart` | résumé rewriting | OpenAI |
| `judge` | borderline fit, answer checks, résumé fact-check, JD-summary grounding | OpenAI |
| `embeddings` | the answer bank's semantic search (1536 dims) | OpenAI |

Each role carries `price_per_mtok` (for the [[LLM budget]]) and `requests_per_second` (client-side rate limit). Switching to Claude, Gemini or Ollama is a config change plus that provider's package; `jobhunt eval` then shows whether the switch made anything worse. See [[config-models]].

## Platform

- Windows 11, PowerShell; async Playwright needs the Proactor event loop, which the CLI, runner and console get, and `langgraph dev` does not ([[ADR-005-async-first]]).
- Chrome: installed Chrome via Playwright `channel="chrome"` (launch), or your automation Chrome over CDP on `:9222` (attach) ([[Launch vs attach]]).
- `langgraph.json` serves 8 graphs to Studio ([[config-langgraph-json]], [[Agent Server and Studio]]).

## Why these and not others

- Graph API over the functional API: [[ADR-001-graph-api]]. SQLite over Postgres: [[ADR-009-sqlite]]. One `httpx` client with its own throttle and cache, no retries of its own: [[ADR-010-http-client]]. No front-end framework or CDN in the console: [[ADR-044-console-redesign]].

## Related

- [[Libraries MOC]]
- [[config-pyproject]]
- [[config-models]]
- [[System architecture]]
- [[Repository layout]]
- [[ADR-003-model-roles]]
- [[ADR-004-own-environment]]
