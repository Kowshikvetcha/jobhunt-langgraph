---
type: library
tags: [jobhunt/library, jobhunt/testing]
source: pyproject.toml, uv.lock, tests/conftest.py
milestone: M0
aliases: [pytest]
---

# lib-pytest

> **The test runner. `uv run pytest` runs the offline suite (37 `test_*.py` files) with fake models, a fake network and local HTML. `-m live` adds real model calls.**

## Version
- Dev group: `pytest>=8.3`; locked **9.2.0**.

## Configuration (`[tool.pytest.ini_options]`)
- `testpaths = ["tests"]` and `addopts = "-m 'not live'"`. The `live` marker is declared there: "calls a real model provider (needs API keys)".
- `asyncio_mode = "auto"` and `asyncio_default_fixture_loop_scope = "function"` come from [[lib-pytest-asyncio]].

## How it is used
- `tests/conftest.py` fixtures: `home` (copies `config/` and `samples/` into `tmp_path`, empty `data/`, `JOBHUNT_HOME` set), `make_services(fast=..., judge=...)` (injects fake models and in-memory DBs) and `jobs_repo`. Tests never touch your `data/`, `state/` or `.env`.
- Heavy use of `tmp_path`, `monkeypatch`, `pytest.raises` and `parametrize`. `need_chrome` skips browser tests when no headless Chrome is available.
- About 157 async and 168 sync test functions.

## Gotchas
- Real Chrome is slow (about 5 s per test), so Chrome availability is checked once per session.
- A test fails if a local evaluation makes any network request ([[Test suite#test_evals.py]]).

## Related
- [[Test suite]]
- [[Test fakes and fixtures]]
- [[Live tests]]
- [[Dependency injection]]
- [[Ch02-tooling]]
