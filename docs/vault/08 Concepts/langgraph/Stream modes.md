---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/streaming]
source: src/jobhunt/cli.py, src/jobhunt/web/app.py
milestone: M1
aliases: [astream, stream_mode, updates, values, messages, custom]
---
# Stream modes

> **In one sentence:** `graph.astream(..., stream_mode=...)` emits while the graph runs — `updates` (each node's update as it finishes), `values` (full state), `messages` (LLM tokens), `custom` (what nodes write) — and with several modes yields `(mode, chunk)` pairs.

## Why it matters here
Discover fetches 100+ sources and the tracker sorts mail in parallel batches; you watch each result arrive instead of waiting for one summary.

## How jobhunt uses it
- `stream_mode="updates"`: `cli.hello` (watch the graph walk its edges) and `cli.triage` ([[cli]]).
- `stream_mode=["updates", "custom"]`: `cli.discover` (Naukri scan progress), `cli.track`, and the console's `/track/stream`, which turns each item into a Server-Sent Event ([[web-app]]).
- `values` and `messages` are unused: structured output has nothing to read until it is whole.

## The shape
```python
async for mode, chunk in graph.astream(inputs, context=ctx, config=cfg,
                                       stream_mode=["updates", "custom"]):
    if mode == "custom":
        print(chunk)                       # from runtime.stream_writer
        continue
    for node, update in chunk.items():     # {node_name: partial_update}
        ...
```

## Gotchas
- Updates of parallel `Send` tasks arrive **as each task finishes**, not at the end of the super-step (pinned by a spike: 0.2/0.8/1.5 s tasks streamed at those times).
- `update` can be `None` for a node that changed nothing: guard with `update or {}`.

## Learn more
[[Ch15-classification-streaming]] · [[Ch16-serving-graphs]] · [[Ch04-reliability]]

## Related
[[Custom stream]] · [[Super-step]] · [[Web console]] · [[Tracker (graph)]] · [[Discover (graph)]]
