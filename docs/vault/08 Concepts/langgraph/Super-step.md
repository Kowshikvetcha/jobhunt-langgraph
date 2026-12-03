---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/discover/nodes.py, src/jobhunt/triage/nodes.py
milestone: M0
aliases: [superstep, barrier, Pregel step, map-reduce]
---
# Super-step

> **In one sentence:** LangGraph runs in rounds: every ready node runs (in parallel), then all their updates are applied together, then edges pick the next set; one round is a super-step, and it is transactional.

## Why it matters here
The super-step boundary is the free barrier behind every map-reduce in jobhunt: a node after a fan-out runs **once**, after every task has finished. It is also the unit a [[Checkpointer]] saves.

## How jobhunt uses it
- Discover: ~114 `fetch_source` tasks share one super-step; `collect` runs once in the next ([[discover-nodes]]).
- Triage: each fan-out is followed by a barrier node — `apply_rules`, `review`, `finish` — that reads the merged reducer output, writes verdicts and plans the next fan-out ([[triage-nodes]]).
- Answers: every `resolve` task finishes before `ask_you` runs once ([[Batched interrupt]]).
- Application: `tailor` and `read_form` start in the same super-step.

## The shape
```text
step 1: plan_sources
step 2: fetch_source x 114   (at most max_concurrency at a time)
step 3: collect              (once, sees all 114 results via the reducer)
```

## Gotchas
- If one parallel branch raises, none of that step's updates apply: hence [[Error handlers]] and [[Errors as data]].
- When **every** task failed, nothing triggered `collect`; `fetch_failed` returns `Command(goto="collect")` so the run still finishes.
- Async parallelism hides waiting, not work: the first discover run was slow because of SQLite commits and HTML parsing, not the network.
- With `stream_mode="updates"` a parallel task's update is emitted when **it** finishes, not at the end of the step ([[Stream modes]]).

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch03-parallelism]] · [[Ch15-classification-streaming]]

## Related
[[Send fan-out]] · [[State and reducers]] · [[max_concurrency]] · [[Joins]] · [[Checkpointer]]
