---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/streaming]
source: src/jobhunt/discover/nodes.py, src/jobhunt/tracker/nodes.py
milestone: M7
aliases: [stream_writer, runtime.stream_writer, stream_mode custom, progress events]
---
# Custom stream

> **In one sentence:** `runtime.stream_writer(data)` inside a node emits `data` on `stream_mode="custom"` immediately, so a long node can report progress before it returns its update.

## Why it matters here
A Naukri scan runs 10–40 minutes inside one node; the tracker fetches and screens mail before any batch is sorted. Without a custom stream you would see nothing until the node ends.

## How jobhunt uses it
- `scan_site` ([[discover-nodes]]): a `progress(p)` callback writes `{"source", "page", "of", "cards", "new", ...}` after each search page; `cli.discover` prints "page 3/12, ...".
- [[tracker-nodes]]: `fetch_mail` writes `{"step": "fetched", ...}`, `screen` `{"step": "screened", ...}`, `classify` `{"step": "sorted", ...}`.
- The console forwards each custom chunk as an SSE `data:` line ([[web-app]]).

## The shape
```python
def progress(p: dict) -> None:
    runtime.stream_writer({"source": task["source"]["id"], **p})

async with services.browser.page(attach=True) as page:
    runtime.heartbeat()
    stats = await naukri.scan(page, cfg, ..., beat=runtime.heartbeat, progress=progress)
```

## Gotchas
- Reporting progress is not making it: under `refresh_on="heartbeat"`, stream writes do **not** restart the idle clock — only `runtime.heartbeat()` does ([[Idle timeout and heartbeat]]).
- Ask for `["updates", "custom"]` to get both; each item is then `(mode, chunk)`.

## Learn more
[[Ch04-reliability]] · [[Ch15-classification-streaming]] · [[Test suite#test_naukri_source.py]]

## Related
[[Stream modes]] · [[Idle timeout and heartbeat]] · [[Runtime context]] · [[Web console]]
