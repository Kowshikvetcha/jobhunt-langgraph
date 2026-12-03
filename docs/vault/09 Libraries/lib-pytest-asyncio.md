---
type: library
tags: [jobhunt/library, jobhunt/testing]
source: pyproject.toml, uv.lock
milestone: M0
aliases: [pytest-asyncio]
---

# lib-pytest-asyncio

> **Lets pytest run `async def test_...` functions on an event loop, so tests await graphs, the browser and the HTTP client directly.**

## Version
- Dev group: `pytest-asyncio>=0.25`; locked **1.5.0**.

## How it is configured
- `asyncio_mode = "auto"`: every `async def` test and fixture runs on a loop without `@pytest.mark.asyncio`, and no test uses that marker.
- `asyncio_default_fixture_loop_scope = "function"`: a fresh loop per test, so no state leaks between graph runs.

## Why
- [[ADR-005-async-first]]: nodes, the HTTP client, Playwright and the checkpointer are all async, and so are about 157 of the tests.

## Gotchas
- Browser tests need a loop that can start subprocesses. The default loop on Windows (Proactor) can.

## Related
- [[lib-pytest]]
- [[Test suite]]
- [[lib-python-stdlib]]
- [[Ch04-reliability]]
