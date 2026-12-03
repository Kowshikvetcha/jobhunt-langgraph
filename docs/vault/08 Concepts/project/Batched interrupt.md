---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/hitl]
source: src/jobhunt/answers/nodes.py, src/jobhunt/answers/state.py
milestone: M4
aliases: [one pause, ask_you, QuestionsReply, decide in parallel ask in one place]
---
# Batched interrupt

> **In one sentence:** collect every open question first (fan-in), then pause **once** with all of them, instead of pausing inside each parallel task.

## Why it matters here
A form with 26 questions must not pause seven times for seven unanswered ones; you answer one coherent list, and no task re-runs the others on resume.

## How jobhunt uses it
- [[answers-nodes]]: `route_questions` sends one `resolve` per question; each returns an item `ok`, `ask` or `skip` and **never pauses**; the `resolved` reducer collects them.
- `ask_you` runs once after the fan-in and puts every `ask` item (label, options, why, the judge-rejected suggestion) in one payload, `kind: "questions"`.
- `_validate` checks values (required? one of the options? a date?) and re-asks with one error per question; `abandon` (from `jobhunt reject`) ends the subgraph.
- `save` writes your answers to the [[Answer bank]] after the pause.

## The shape
```python
while True:
    reply: QuestionsReply = interrupt(payload, response_schema=QuestionsReply)
    if reply.abandon:
        return {"abandoned": True, "given": {}}
    given, errors = _validate(asks, reply.answers)
    if not errors:
        return {"given": given}
    payload = {**payload, "errors": errors}
```

## Gotchas
- No questions → `ask_you` returns without calling `interrupt()`.
- A partial `jobhunt answer --set` sends only what you gave; the graph's own validation asks for the rest.

## Learn more
[[Ch10-subgraphs]] · [[ADR-023-answers-subgraph]] · [[Test suite#test_answers_flow.py]]

## Related
[[Interrupts]] · [[Send fan-out]] · [[Answers (subgraph)]] · [[Answer bank]] · [[CLI reference#jobhunt answer]]
