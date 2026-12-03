---
type: config
tags: [jobhunt/config, jobhunt/privacy]
source: .env.example, src/jobhunt/core/env.py
milestone: M0
aliases: [.env, .env.example]
---

# env-file

> **`.env` (gitignored, created from `.env.example`) — provider API keys and the tracing switch. The project reads ONLY this file.**

## Variables (names only)

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | key for the OpenAI roles in [[config-models]] |
| `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY` | commented out; only for providers your roles use |
| `JOBHUNT_TRACING` | `true` turns LangSmith tracing on **through the anonymizer** ([[ADR-007-tracing]]) |
| `LANGSMITH_API_KEY` | LangSmith key (tracing, `jobhunt eval --langsmith`) |
| `LANGSMITH_ENDPOINT` | commented out; non-default endpoint |

Do **not** set `LANGSMITH_TRACING=true`: that would trace without masking.

## How it is read

- `activate_project_env(root)` in [[core-env]] runs before any provider client is created ([[core-services]]).
- It loads `.env` with python-dotenv and **removes inherited variables** with project-owned prefixes (`OPENAI_`, `ANTHROPIC_`, `LANGSMITH_`, `LANGCHAIN_`, `JOBHUNT_`, `GOOGLE_API_KEY`, `GEMINI_`, `OLLAMA_`, ...) that `.env` does not set — so a machine-wide key or base URL can never silently change which account a run uses ([[Env isolation]], [[ADR-004-own-environment]]).
- `JOBHUNT_TRACING` → `AppSettings.tracing_enabled` ([[core-settings]], [[core-tracing]]).
- `langgraph dev` loads the same file (`"env": ".env"` in [[config-langgraph-json]]).
- `jobhunt init` copies `.env.example` to `.env` if missing ([[core-setup]]).

## Rules

- Secrets live only here — never in [[data-private-values]] or settings files.
- `core/env.py` imports `dotenv` (python-dotenv), which `pyproject.toml` does not list directly: it arrives as a dependency of [[lib-pydantic-settings]] (itself not imported anywhere in `src/`).
- `JOBHUNT_HOME` (not in the file) points the project root elsewhere; tests use it with a temp folder.

## Related

- [[core-env]]
- [[Env isolation]]
- [[ADR-004-own-environment]]
- [[ADR-007-tracing]]
- [[Privacy model]]
- [[Runbook - first-time setup]]
