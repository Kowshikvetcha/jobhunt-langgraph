---
type: module
tags: [jobhunt/module, jobhunt/apply, jobhunt/graph]
source: src/jobhunt/apply/graph.py
milestone: M3
aliases: [apply/graph.py, jobhunt.apply.graph, application graph wiring, GRAPH_VERSION]
---

# apply-graph

> **The wiring of the application graph: one checkpointed thread per job attempt that pauses for your review, answers, approval, hand-off or "did it go through?".**

## Purpose

`apply/graph.py` declares the `application` StateGraph: which nodes exist, how they connect, and which edges are conditional. The node bodies live in [[apply-nodes]] and [[apply-submit]]; the answers subgraph comes from [[answers-graph]]. It also defines `GRAPH_VERSION`, stamped on every checkpoint and on the applications row so a thread paused for days still says which version of the graph started it.

## Where it sits

- Compiled with a checkpointer **and** a store by [[apply-driver]] (`open_graph`), which the CLI ([[cli]]), the daily [[runner]] and the console ([[web-app]]) use.
- The module-level `graph = build().compile(name="application")` has no checkpointer: it is what `langgraph dev` / Studio serve (they add their own; see [[config-langgraph-json]]) and what `jobhunt diagrams` draws.
- Overview of the whole flow: [[Application (graph)]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `GRAPH_VERSION` | const | `"application-v7"`. v2 answers subgraph (M4), v3 tailor (M5), v4 fill_form (M6a), v5 live submit (M6b), v6 read_form + form agent + handoff (M6c), v7 Naukri + `answers_again` (M7) |
| `build()` | function | Returns the uncompiled `StateGraph(ApplicationState, context_schema=AppContext, input_schema=ApplicationInput)` |
| `graph` | const | `build().compile(name="application")` for Studio and diagrams |

## Nodes

| Node | Body | Pauses? |
|---|---|---|
| `load_job` | [[apply-nodes]] | no |
| `review` | [[apply-nodes]] | yes, `kind: "review"` (`Decision`) |
| `read_form` | [[apply-nodes]] (browser read, maybe the [[apply-form-agent]]) | no |
| `tailor` | [[apply-nodes]], calls the [[tailor-graph]] | no |
| `answers` | the compiled [[answers-graph]] added as a node | yes, inside: `kind: "questions"` |
| `answers_again` | the **same** compiled answers subgraph, second name | yes, inside |
| `fill_form` | [[apply-nodes]] | no |
| `prepare` | [[apply-nodes]] | no |
| `approve` | [[apply-nodes]] | yes, `kind: "approve"` (`Decision` + packet hash) |
| `submit` | [[apply-submit]] | no |
| `check_sent` | [[apply-submit]] | yes, `kind: "check_sent"` (`SentAnswer`) |
| `handoff` | [[apply-nodes]] | yes, `kind: "handoff"` (`HandoffAnswer`) |
| `record` | [[apply-nodes]] | no |

## Edges and routing

| From | To | How |
|---|---|---|
| START | `load_job` | edge |
| `load_job` | `["tailor", "read_form"]` or `review` | `route_after_load`: qualified → both in one super-step (static fan-out), else `review` |
| `review` | `["tailor", "read_form"]` or `record` | `route_after_review` |
| `read_form` | `answers` | edge (the page is the list of questions) |
| `tailor`, `answers` | `fill_form` | **join** `add_edge(["tailor","answers"], "fill_form")` |
| `fill_form` | `prepare` | edge |
| `prepare` | `approve` / `handoff` / `record` | `route_after_prepare` |
| `handoff` | `record` | edge |
| `approve` | `submit` / `record` | `route_after_approve` |
| `submit` | `check_sent` / `fill_form` / `answers_again` / `record` | `route_after_submit` (unconfirmed / changed / new_questions / anything else) |
| `answers_again` | `fill_form` | plain edge, **not** the join |
| `check_sent` | `record` | edge |
| `record` | END | edge |

No node has a RetryPolicy, TimeoutPolicy or CachePolicy: errors stop the run, the reason lands on the applications row, and `jobhunt continue` resumes from the last checkpoint.

```mermaid
flowchart TD
    S((START)) --> load_job
    load_job -- qualified --> tailor & read_form
    load_job -- otherwise --> review{{review pause}}
    review -- approve --> tailor & read_form
    review -- reject --> record
    read_form --> answers[[answers subgraph]]
    tailor[[tailor: calls subgraph]] --> fill_form
    answers --> fill_form
    fill_form --> prepare
    prepare --> approve{{approve pause}}
    prepare -. hand-off .-> handoff{{handoff pause}} --> record
    prepare -. abandoned / closed .-> record
    approve -- approve --> submit
    approve -- reject --> record
    submit -- done / refused / dry run --> record
    submit -. unconfirmed .-> check_sent{{check_sent pause}} --> record
    submit -. changed .-> fill_form
    submit -. new_questions .-> answers_again[[answers_again]] --> fill_form
    record --> E((END))
```

The generated drawings are in `docs/graphs/application.md` and `docs/graphs/application_xray.md` (the xray version expands `answers`, `answers_again` and even `tailor`, because LangGraph finds compiled graphs used inside a node function).

## Design decisions

- [[ADR-018-thread-per-attempt]] — one top-level thread `job:<id>:<n>` per attempt, `durability="sync"`.
- [[ADR-023-answers-subgraph]] — answers is a compiled subgraph added as a node.
- [[ADR-026-subgraph-called-from-node]] — tailor is called from a node instead.
- [[ADR-029-greenhouse-dry-run-fill]] — `fill_form` between the join and `prepare`.
- [[ADR-030-live-submit-protocol]] — `submit` and `check_sent`.
- [[ADR-032-portal-forms-read-from-the-page]] / [[ADR-034-handoff-to-you]] — `read_form` and `handoff`.
- [[ADR-036-naukri-apply-after-approval]] — `answers_again`.

## Concepts used

[[StateGraph]] · [[Conditional edges]] · [[Joins]] · [[Super-step]] · [[Subgraphs]] · [[Interrupts]] · [[Input and output schemas]] · [[Runtime context]] · [[Checkpointer]] · [[Store]] · [[Agent Server and Studio]]

## Libraries

[[lib-langgraph]]

## Tests

[[Test suite#test_application.py]] · [[Test suite#test_answers_flow.py]] · [[Test suite#test_naukri_flow.py]] · [[Test suite#test_submit_flow.py]]

## Gotchas

- `# LEARN:` a compiled graph added as a node is compiled **without** a checkpointer: inside a checkpointed parent it is saved in the parent's thread, and its interrupt pauses the parent.
- `# LEARN:` the join fires once both `tailor` and `answers` have finished **since it last fired**. It does not matter that `answers` starts a step later (after `read_form`) or waits days for you.
- `# LEARN:` why `answers_again` exists: routing a Naukri follow-up question back into `answers` would leave `fill_form` waiting forever on the join, because `tailor` never runs again. A second node with a plain edge has no such wait, and each run gets its own checkpoint namespace.
- Bump `GRAPH_VERSION` whenever nodes change: threads started earlier keep their old version in metadata.

## Related

[[pkg-apply]] · [[apply-nodes]] · [[apply-submit]] · [[apply-state]] · [[apply-driver]] · [[answers-graph]] · [[tailor-graph]] · [[Application (graph)]] · [[Ch08-interrupts]] · [[Ch10-subgraphs]]
