---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/reliability]
source: src/jobhunt/discover/graph.py, src/jobhunt/discover/nodes.py, src/jobhunt/core/browser.py
milestone: M7
aliases: [idle_timeout, heartbeat, runtime.heartbeat, refresh_on, site_timeout]
---
# Idle timeout and heartbeat

> **In one sentence:** `TimeoutPolicy(idle_timeout=..., refresh_on="heartbeat")` cancels a node after a period with no progress, where progress is each call to `runtime.heartbeat()`; `run_timeout` stays a hard cap that heartbeats never extend.

## Why it matters here
A healthy Naukri scan takes 10–40 minutes; a hung page should stop it in minutes. One fixed `run_timeout` cannot do both jobs.

## How jobhunt uses it
- `site_timeout(cfg)` in [[discover-graph]]: `run_timeout = scan_max_minutes * 60` (40 min), `idle_timeout = scan_idle_seconds` (180 s), `refresh_on="heartbeat"` ([[config-settings]], `[naukri]`).
- `scan_site` in [[discover-nodes]] calls `runtime.heartbeat()` once the browser lock and page are held, and passes `beat=runtime.heartbeat` to `naukri.scan`, which beats after every page that loads ([[discover-sources-naukri]]).
- `SITE_RETRY = RetryPolicy(max_attempts=1)`: a cancelled scan is not retried; `fetch_failed` records the `NodeTimeoutError` as an `error` row, and postings already saved per page are kept.

## The shape
```python
def site_timeout(cfg: NaukriSettings) -> TimeoutPolicy:
    return TimeoutPolicy(run_timeout=cfg.scan_max_minutes * 60,
                         idle_timeout=cfg.scan_idle_seconds, refresh_on="heartbeat")
```

## Gotchas
- With `refresh_on="auto"`, stream writes and other events count as progress; a spike showed a node that streamed every 0.4 s but never heartbeat was cancelled under `"heartbeat"`.
- Cancellation is cooperative: Playwright awaits are cancellable; the browser lock is released by a direct call (not awaited) so a cancel cannot leave it held ([[core-browser]]).

## Learn more
[[Ch04-reliability]] · [[ADR-035-naukri-scan-in-the-browser]] · [[Test suite#test_naukri_source.py]]

## Related
[[TimeoutPolicy]] · [[Custom stream]] · [[Error handlers]] · [[Launch vs attach]] · [[Discover (graph)]]
