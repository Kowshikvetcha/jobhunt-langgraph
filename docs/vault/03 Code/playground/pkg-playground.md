---
type: package
tags: [jobhunt/package, jobhunt/playground]
source: src/jobhunt/playground/
milestone: M0
aliases: [playground, jobhunt.playground, learning graphs]
---

# playground/

> **Small learning graphs, not part of the pipeline: a JD summariser with a judge loop, and an event-loop probe.**

## Place in the system

`playground` is where the project first learned LangGraph (M0). Neither graph touches the domain database or the job pipeline. `jd_summary` runs from `jobhunt hello` and Studio; `loop_probe` runs from Studio only. Both are registered in [[config-langgraph-json]], so [[Agent Server and Studio]] can load them.

## Modules

| Module | Role |
|---|---|
| [[playground-jd-summary]] | clean → summarise → judge, with a retry loop; structured output, two model roles, budget |
| [[playground-loop-probe]] | one node reporting the event loop type, platform and Python version |
| `__init__.py` | docstring: "Small learning graphs. Not part of the pipeline." |

## Dependencies between modules

```mermaid
flowchart TD
    cli[cli: jobhunt hello] --> jd[playground/jd_summary.py]
    studio[langgraph dev / Studio] --> jd
    studio --> lp[playground/loop_probe.py]
    jd --> ctx[core/context.py]
    jd --> budget[core/budget.py]
    jd --> models[core/models.py]
```

The two modules do not import each other. `loop_probe` imports nothing from jobhunt.

## Design decisions

[[ADR-001-graph-api]] · [[ADR-003-model-roles]] · [[ADR-005-async-first]]

## Tests

[[Test suite#test_jd_summary.py]]; `loop_probe` has no test.

## Related

- [[JD summary (graph)]]
- [[Loop probe (graph)]]
- [[Ch01-langgraph-mental-model]]
- [[Ch02-tooling]]
- [[Code MOC]]
- [[Learn MOC]]
