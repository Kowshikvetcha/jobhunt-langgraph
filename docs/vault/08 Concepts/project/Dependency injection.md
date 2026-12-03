---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/testing]
source: src/jobhunt/core/services.py, src/jobhunt/core/context.py, tests/fakes.py
milestone: M0
aliases: [Services, build_services, default_services, fakes, injected dependencies]
---
# Dependency injection

> **In one sentence:** everything a node needs from the outside world — settings, models, budget, stores, browser, Gmail, HTTP — arrives as one `Services` bundle in the run's context, so tests hand in fakes and nodes never build their own.

## Why it matters here
The whole test suite runs offline with fake models, a fixture browser and fake Gmail against the real graph code; real runs use the same nodes with real services.

## How jobhunt uses it
- `Services` dataclass in [[core-services]]: `settings`, `models` ([[Model roles]]), `budget`, `jobs`, `triage`, `applications`, `browser`, `attempts`, `gmail`, `mail`, `env`.
- `build_services()` activates the project env first ([[Env isolation]]), loads settings, opens separate SQLite connections per store (applications/attempts keep `synchronous=FULL`); `default_services()` caches it; `adefault_services()` builds it off the event loop.
- Nodes call `get_services(runtime)` / `get_http(runtime)` ([[core-context]], [[Runtime context]]).
- Tests: fake chat models with structured output, `RoutedFakeChatModel`, `BagOfWordsEmbeddings`, `FixtureBrowser`, fake Gmail ([[Test fakes and fixtures]]), and a throwaway project home per test (`tests/conftest.py`).

## The shape
```python
await graph.ainvoke(inputs, config,
    context=AppContext(services=services, mode=app["mode"], http=http))
# a test: AppContext(services=make_services(models=FakeModels(...), browser=FixtureBrowser()))
```

## Gotchas
- A bare call without context falls back to the project's **real** configuration; `submit` now refuses before touching services when there is no applications row.
- Fakes that fake too much hide bugs: the Gmail security-code bug needed a test that faked only the API under the real reader.

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch12-browser-nodes]] · [[Ch02-tooling]]

## Related
[[Runtime context]] · [[Test fakes and fixtures]] · [[Route interception]] · [[Launch vs attach]] · [[core-services]]
