---
type: package
tags: [jobhunt/package, jobhunt/tailor]
source: src/jobhunt/tailor/__init__.py
milestone: M5
aliases: [tailor, jobhunt.tailor, résumé tailoring]
---

# pkg-tailor

> **A résumé per job: rules choose, an LLM rewrites, code and a judge check, and anything that fails goes back to your own wording.**

## Purpose

`jobhunt.tailor` builds the tailored résumé that goes into every approval packet. `__init__.py` holds only a one-line docstring. The subgraph is called from the application's `tailor` node and also runs alone (`jobhunt tailor <job>`). Overview: [[Tailor (subgraph)]].

## Modules

| Note | File | Role |
|---|---|---|
| [[tailor-graph]] | `tailor/graph.py` | subgraph wiring, the bounded loop |
| [[tailor-state]] | `tailor/state.py` | private working state |
| [[tailor-nodes]] | `tailor/nodes.py` | load_master, rewrite, check, compose, render |
| [[tailor-checks]] | `tailor/checks.py` | rules on drafts, repair, baseline |
| [[tailor-prompts]] | `tailor/prompts.py` | writer and judge prompts, schemas |
| [[tailor-select]] | `tailor/select.py` | keywords, projects, stack line, ordering |
| [[tailor-resume]] | `tailor/resume.py` | master parsing, ids, masking |
| [[tailor-render]] | `tailor/render.py` | HTML and PDF |

```mermaid
flowchart LR
    M[master résumé] --> RS[tailor-resume: ids + masking]
    RS --> SEL[tailor-select: keywords, projects]
    SEL --> W[rewrite: smart] --> C[check: rules, then judge]
    C -- findings --> W
    C --> CO[compose: repair] --> R[render: md / html / diff / pdf]
```

## Design decisions

[[ADR-024-tailor-evaluator-optimizer]] · [[ADR-025-pdf-and-artifacts]] · [[ADR-026-subgraph-called-from-node]] · [[ADR-027-reversible-masking]]

## Concepts used

[[Evaluator-optimizer]] · [[Citations]] · [[Reversible masking]] · [[Content-addressed artifacts]] · [[State mapping]] · [[LLM-as-judge]] · [[Fail closed]]

## Tests

[[Test suite#test_tailor_graph.py]] · [[Test suite#test_tailor_rules.py]]

## Related

[[Tailor (subgraph)]] · [[pkg-apply]] · [[pkg-answers]] · [[data-resume-source]] · [[CLI reference#jobhunt tailor]] · [[Ch11-workflow-patterns]] · [[Code MOC]]
