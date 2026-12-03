---
type: graph
tags: [jobhunt/graph, jobhunt/tailor]
source: src/jobhunt/tailor/graph.py, src/jobhunt/tailor/nodes.py, src/jobhunt/tailor/state.py
milestone: M5
aliases: [tailor subgraph, tailor graph]
---

# Tailor (subgraph)

> **An evaluator-optimizer loop: the smart model rewrites the master résumé for one job, rules and a judge check every claim, and the loop stops after `max_rounds` — falling back to the untouched master.**

## Purpose

A résumé aimed at the job's keywords without a single invented claim. The writer may only rephrase what the master says; a missing judge verdict fails closed.

## Diagram

```mermaid
flowchart LR
    S((START)) --> load_master
    load_master -- "LLM on" --> rewrite
    load_master -- "no LLM" --> compose
    load_master -. "missing / invalid" .-> E((END))
    rewrite -- "draft" --> check
    rewrite -- "stopped" --> compose
    check -- "problems, round < max" --> rewrite
    check -- "ok or out of rounds" --> compose
    compose --> render --> E
```

## State

[[tailor-state]]: `TailorInput(job_id, job)`, `TailorOutput(tailored)`; internal `master`, `keywords`, `vocabulary`, `projects`, `stack_line`, `coverage_before`, `fallback`, `round`, `max_rounds`, `draft`, `problems`, `stopped`, `checks: Annotated[list, operator.add]`, `final`.

## Nodes

| Node | What it does | Module |
|---|---|---|
| `load_master` | parses the master résumé, job keywords, picks projects (by tags, max 2) | [[tailor-resume]], [[tailor-select]] |
| `rewrite` | smart model returns a `Draft`; budget or parse error → `stopped` | [[tailor-prompts]], [[core-budget]] |
| `check` | `check_draft` rules, then judge `FactCheck` | [[tailor-checks]] |
| `compose` | chosen draft or the master fallback | [[tailor-nodes]] |
| `render` | HTML → PDF, content-addressed in the artifacts folder | [[tailor-render]] |

## Policies

`[tailor] max_rounds` (2) bounds the loop. Private values are masked before the model sees the text and restored after ([[Reversible masking]]).

## Interrupts and checkpointing

None. Invoked from inside the application's `tailor` node (`tailor_graph.ainvoke({"job_id", "job"})`), so it inherits the parent's thread when called there ([[ADR-026-subgraph-called-from-node]], [[State mapping]]).

## How it is run

Inside the [[Application (graph)]]; standalone with `jobhunt tailor JOB_ID [--no-llm] [--no-pdf]` ([[CLI reference#jobhunt tailor]]); Studio graph `tailor`.

## ADRs

[[ADR-024-tailor-evaluator-optimizer]] · [[ADR-025-pdf-and-artifacts]] · [[ADR-026-subgraph-called-from-node]] · [[ADR-027-reversible-masking]]

## Chapters

[[Ch11-workflow-patterns]]

## Tests

[[Test suite#test_tailor_graph.py]] · [[Test suite#test_tailor_rules.py]]

## Related

- [[Graphs MOC]]
- [[Application (graph)]]
- [[pkg-tailor]]
- [[Evaluator-optimizer]]
- [[Content-addressed artifacts]]
- [[data-resume-source]]
