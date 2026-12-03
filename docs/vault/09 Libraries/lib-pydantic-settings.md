---
type: library
tags: [jobhunt/library, jobhunt/config]
source: pyproject.toml, uv.lock, src/jobhunt/core/env.py
milestone: M0
aliases: [pydantic-settings, python-dotenv, dotenv]
---

# lib-pydantic-settings

> **Declared as a dependency, but its `BaseSettings` is never imported. What the code actually uses from it is `python-dotenv`, which it pulls in.**

## Version
- `pydantic-settings>=2.6` (runtime); locked **2.16.3**.
- Brings `python-dotenv` (locked 1.2.4). That package isn't declared in `pyproject.toml`, but [[core-env]] imports it directly. langgraph-cli also depends on it, but only in the dev group.

## What the code does instead
- Settings are plain [[lib-pydantic]] `BaseModel`s. [[core-settings]] loads `config/settings.toml`, deep-merges the gitignored `data/preferences.toml` on top with `tomllib`, and validates the result ([[ADR-006-personal-data]]).
- Environment: [[core-env]] `activate_project_env()` calls `dotenv_values(".env")`, then **removes** inherited variables with provider/tracing prefixes (`OPENAI_`, `ANTHROPIC_`, `LANGSMITH_`, `JOBHUNT_`, ...) that `.env` doesn't set ([[ADR-004-own-environment]]). `BaseSettings` would read the environment, which is the opposite of the goal.

## Gotchas
- Removing `pydantic-settings` would remove `python-dotenv` from a runtime install too. Declaring `python-dotenv` directly would make the dependency explicit.
- `JOBHUNT_HOME` is kept on purpose: tests point it at a temp folder.

## Related
- [[Env isolation]]
- [[env-file]]
- [[config-settings]]
- [[config-pyproject]]
- [[Test suite#test_core.py]]
