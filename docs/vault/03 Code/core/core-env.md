---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/config]
source: src/jobhunt/core/env.py
milestone: M0
aliases: [core/env.py, jobhunt.core.env, activate_project_env, EnvReport, ISOLATED_PREFIXES]
---

# core/env.py

> **Makes `os.environ` reflect only the project's own `.env` for provider and tracing variables: inherited copies from the machine are removed before any model client exists.**

## Purpose

LangChain provider SDKs read `os.environ` directly (`OPENAI_API_KEY`, `ANTHROPIC_BASE_URL`, `LANGSMITH_TRACING`, ...). A machine-wide variable could silently change which endpoint or account a run talks to. This module loads `.env` and **drops every inherited variable with a project-owned prefix that `.env` does not set**, so "what this project talks to" depends on this project alone ([[ADR-004-own-environment]]). It is also what keeps `LANGSMITH_TRACING` from ever switching on un-anonymized tracing ([[ADR-007-tracing]]).

## Where it sits

- **Called by:** [[core-services]] `build_services()`, as its very first step ("must run before any provider client is created").
- **Calls:** `python-dotenv`'s `dotenv_values` (no project modules).
- **Read by:** [[cli]] `doctor`, which prints the `EnvReport` (names only, never values).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `ISOLATED_PREFIXES` | const | `OPENAI_`, `AZURE_OPENAI_`, `ANTHROPIC_`, `GOOGLE_API_KEY`, `GEMINI_`, `OLLAMA_`, `MISTRAL_`, `GROQ_`, `DEEPSEEK_`, `XAI_`, `TOGETHER_`, `FIREWORKS_`, `HUGGINGFACEHUB_`, `LANGSMITH_`, `LANGCHAIN_`, `JOBHUNT_` |
| `EnvReport` | dataclass | `env_file`, `env_file_found`, `loaded` (names), `removed_inherited` (names) |
| `activate_project_env(root, *, environ=None)` | function | reads `root/.env`, deletes inherited prefixed keys not in it (except `JOBHUNT_HOME`), sets the `.env` values, returns the report |

## How it works

1. `dotenv_values(.env)`, keeping only non-empty values.
2. For every key in the environment that starts with an isolated prefix, is not in `.env`, and is not `JOBHUNT_HOME`: delete it.
3. Copy every `.env` value into the environment.
4. Return the sorted names loaded and removed.

`environ` is injectable so the test can use a plain dict instead of the real process environment.

## Design decisions

- [[ADR-004-own-environment]] — uv-managed Python, project-owned variables.
- [[ADR-007-tracing]] — `LANGSMITH_TRACING` is never used; inherited copies are removed here.

## Concepts used

[[Env isolation]] · [[Privacy model]] · [[LangSmith tracing]]

## Libraries

[[lib-python-stdlib]] (`os`) · `python-dotenv` (arrives through other dependencies; no library note) · [[lib-uv]] (the other half of the "own environment" decision)

## Config and data

[[env-file]] (`.env`, from `.env.example` via `jobhunt init`)

## Tests

[[Test suite#test_core.py]] — `test_env_keeps_project_values_and_drops_inherited`.

## Gotchas

- `JOBHUNT_HOME` is kept even when inherited: tests and launchers set it on purpose to point the project at another folder.
- Only prefixed names are touched; unrelated variables (e.g. `PATH`) are left alone.
- The report carries **names only**: `doctor` can show what was loaded without ever printing a key.

## Related

- [[core-services]]
- [[core-tracing]]
- [[core-settings]]
- [[env-file]]
- [[Env isolation]]
- [[ADR-004-own-environment]]
- [[pkg-core]]
