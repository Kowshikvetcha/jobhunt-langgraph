---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/cli.py, src/jobhunt/runner.py, src/jobhunt/core/settings.py
milestone: M1
aliases: [concurrency cap, max_concurrency config]
---
# max_concurrency

> **In one sentence:** a run-config key, `config={"max_concurrency": n}`, that caps how many tasks of one super-step run at the same time.

## Why it matters here
A fan-out of 114 boards or dozens of LLM calls must not hit one host or one provider all at once. The cap, per-host throttling and per-role rate limits together keep runs fast but polite.

## How jobhunt uses it
- Settings ([[config-settings]]): `[discover] max_concurrency = 16`, `[triage.llm] max_concurrency = 8`, `[tracker] max_concurrency = 4`.
- Passed by `cli.discover` / `cli.triage` / `cli.track` ([[cli]]), by `runner.step_discover` / `step_triage` / `step_track` ([[runner]]) and by the console's `/track/stream` ([[web-app]]).
- Works with `HostThrottle` in [[core-http]] (a gap per host) and `registry.interleave()` in [[discover-registry]] (round-robin by ATS so one host cannot hold every slot).
- LLM calls are also limited by a per-role `InMemoryRateLimiter` built in [[core-models]].
- The evals harness passes its own `max_concurrency` to `aevaluate` ([[LangSmith evaluations]]).

## The shape
```python
async for mode, chunk in graph.astream(
    inputs,
    context=AppContext(services=services, http=http),
    config={"max_concurrency": s.discover.max_concurrency},
    stream_mode=["updates", "custom"],
): ...
```

## Gotchas
- It is config, not a node option: the same compiled graph runs with different caps from CLI, runner and tests.
- Waiting in a host's queue or for the rate limiter counts toward the node's [[TimeoutPolicy]] — hence the generous 180 s / 300 s caps.

## Learn more
[[Ch03-parallelism]] · [[Ch06-models-judges-cost]] · [[ADR-010-http-client]]

## Related
[[Send fan-out]] · [[Super-step]] · [[Model roles]] · [[core-http]] · [[config-models]]
