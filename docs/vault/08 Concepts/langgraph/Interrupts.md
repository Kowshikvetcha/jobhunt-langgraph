---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/hitl]
source: src/jobhunt/apply/nodes.py, src/jobhunt/apply/submit.py, src/jobhunt/answers/nodes.py
milestone: M3
aliases: [interrupt, response_schema, human in the loop, pause, GraphInterrupt]
---
# Interrupts

> **In one sentence:** `interrupt(payload, response_schema=Model)` pauses a thread and hands `payload` to a person; a later `Command(resume=value)` re-runs the paused node from its first line, and this time `interrupt()` returns `value`.

## Why it matters here
Nothing is sent without you. Every decision point is a pause that survives days and is answered from any process (CLI, console, daily run).

## How jobhunt uses it
| Node | Payload `kind` | Response schema |
|---|---|---|
| `review` ([[apply-nodes]]) | `review` | `Decision` |
| `approve` ([[apply-nodes]]) | `approve` | `Decision` (+ packet hash) |
| `handoff` ([[apply-nodes]]) | `handoff` | `HandoffAnswer` |
| `check_sent` ([[apply-submit]]) | `check_sent` | `SentAnswer` |
| `ask_you` ([[answers-nodes]]) | `questions` | `QuestionsReply` |

## The shape
```python
while True:
    answer: Decision = interrupt(payload, response_schema=Decision)
    if answer.decision == "reject" or answer.packet_hash == state["packet_hash"]:
        break
    payload = {**payload, "error": "that approval was for another packet ..."}
return {"approval": {**answer.model_dump(), "at": utc_now()}, "outcome": None}
```

## Gotchas
- Code before `interrupt()` runs again on **every** resume: interrupt nodes only build payloads; effects live in later nodes (`record`, `save`, `submit`).
- A wrong **shape** raises `ValidationError` and nothing is saved; a wrong **value** is re-asked with another `interrupt()` in the same node — resume values match calls by order.
- An interrupt inside a subgraph pauses the parent ([[Subgraphs]]).

## Learn more
[[Ch08-interrupts]] · [[Ch10-subgraphs]] · [[ADR-020-approval-binding]] · [[Test suite#test_application.py]]

## Related
[[Command resume]] · [[Batched interrupt]] · [[Approval packet hash]] · [[Hand-off]] · [[Runbook - review and approve]]
