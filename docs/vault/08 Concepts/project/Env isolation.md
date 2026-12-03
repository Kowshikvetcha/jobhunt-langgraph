---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/privacy]
source: src/jobhunt/core/env.py, pyproject.toml
milestone: M0
aliases: [activate_project_env, ISOLATED_PREFIXES, own environment, uv-managed Python]
---
# Env isolation

> **In one sentence:** jobhunt uses only its own `.env` for provider keys and tracing settings, removing inherited variables with the same prefixes, and only a uv-managed Python in its own `.venv`.

## Why it matters here
LangChain SDKs read `os.environ` directly. A machine-wide `ANTHROPIC_BASE_URL` or `LANGSMITH_TRACING` would silently change which endpoint or account a run uses — on the development machine one did ([[ADR-004-own-environment]]).

## How jobhunt uses it
- `activate_project_env(root)` in [[core-env]] loads [[env-file]] and drops inherited variables with `ISOLATED_PREFIXES` (`OPENAI_`, `ANTHROPIC_`, `LANGSMITH_`, `LANGCHAIN_`, `JOBHUNT_`, …) that `.env` does not set; returns an `EnvReport`.
- `build_services()` calls it **before** any provider client exists ([[core-services]]); `jobhunt doctor` shows the report and the interpreter path.
- `[tool.uv] python-preference = "only-managed"` in [[config-pyproject]]; everything runs via `uv run` ([[lib-uv]]); the scheduled task's wrapper uses the project `.venv` ([[script-jobhunt-daily-cmd]]).

## The shape
```python
env = activate_project_env(root)   # must run before any provider client is created
settings = load_settings(root)
```

## Gotchas
- Removing `LANGSMITH_TRACING` is also a privacy control: tracing only happens through the anonymizing client ([[LangSmith tracing]]).

## Learn more
[[Ch02-tooling]] · [[ADR-004-own-environment]] · [[Test suite#test_core.py]]

## Related
[[LangSmith tracing]] · [[Privacy model]] · [[env-file]] · [[Dependency injection]] · [[Runbook - first-time setup]]
