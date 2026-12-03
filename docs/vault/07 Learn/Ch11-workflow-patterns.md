---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/tailor]
source: docs/learn/11-workflow-patterns.md
milestone: M5
aliases: ["Chapter 11", "11 — Workflow patterns"]
---

# Ch11 — Workflow patterns: evaluator-optimizer, and a subgraph called from a node

> **The five workflow patterns all appear in this repo; tailoring is an evaluator-optimizer made trustworthy by citations, rules-before-judge, specific feedback, a bounded loop and a fail-closed end — and it's called from a node with explicit state mapping.**

## The problem
An LLM tailors a résumé far better than keyword reordering, but it **invents** (adds tools, inflates ownership and numbers). One invented claim is worse than none. So: let a model write, make every claim checkable, check it, send failures back, never ship what still fails.

```mermaid
flowchart LR
    S((START)) --> load_master
    load_master -- "LLM on" --> rewrite
    load_master -. "LLM off / no JD" .-> compose
    rewrite -- "draft with citations" --> check
    check -- "findings, rounds left" --> rewrite
    check -- "passes / no rounds left" --> compose
    compose --> render --> E((END))
```

## Concepts taught
- [[Workflow vs agent]] — the five patterns here: prompt chaining (`tailor`, `jd_summary`), routing (triage verdicts), parallelization (discover, tailor ∥ answers), orchestrator–worker (answers' `resolve` tasks), evaluator–optimizer (tailor).
- [[Evaluator-optimizer]] done right:
  - **a.** checkable output — [[Citations]] to master bullet ids of the same role;
  - **b.** layered evaluation — free code rules first, the judge only if they pass;
  - **c.** specific feedback with the previous draft;
  - **d.** a bounded loop — `max_rounds` copied into state;
  - **e.** a [[Fail closed]] end — failing items revert to your wording; missing judge verdict fails the item.
- Rules where rules suffice — keywords, project picks (specific tag, max 2), core-stack line, baseline order.
- [[Reversible masking]] — numbered placeholders, header never sent, `render` rebuilds the Masker.
- [[State mapping]] / [[Subgraphs]] — the application's `tailor` node calls the graph and maps in/out; context, checkpointer (`tailor:<task id>`) and callbacks carry over; not re-run on resume.
- [[Content-addressed artifacts]] — `render` writes into a folder named by the Markdown's hash; the PDF's own hash in the packet.

## A real run
Fit-88 data-engineering job, 2 roles / 10 bullets: 1 round, 1 `smart` + 1 `judge` call, $0.0146; 8 of 10 bullets kept, 5 rewritten; a core-stack line, one project; a one-page PDF.

## In this repo
- [[tailor-graph]] · [[tailor-nodes]] (`load_master`, `rewrite`, `check`, `route_after_check`, `compose`, `render`, `file_stem`)
- [[tailor-checks]] (`check_draft`, `repair`, `baseline_final`) · [[tailor-prompts]] (`Draft`, `FactCheck`)
- [[tailor-select]] · [[tailor-resume]] · [[tailor-render]] · [[core-pii]] (`Masker`)
- [[apply-nodes]] — `tailor`: the call and mapping
- [[Test suite#test_tailor_rules.py]] · [[Test suite#test_tailor_graph.py]] · graph: [[Tailor (subgraph)]]

## Gotchas we hit
- **`"40".rstrip("0")` is `"4"`** — zeros are now stripped only after a decimal point.
- **Whole words cut both ways** — "Spark" ≠ "PySpark", deliberately.
- **A listed skill is not evidence** — tech terms must be in the *cited* bullets (summary excepted).
- **xray found the called subgraph** — Studio draws it inside the application.
- **PDFs aren't byte-reproducible** — folder by Markdown hash, packet by PDF hash.
- **Board slugs make poor file names** — `file_stem` capitalises all-lowercase names.
- **Blocking I/O in async code** — `Path.write_bytes` moved to `asyncio.to_thread`.

## Try it
- [[CLI reference#jobhunt tailor]] — `--no-llm --no-pdf` for the free baseline
- [[CLI reference#jobhunt apply]] then [[CLI reference#jobhunt review]] — résumé changes in the packet
- [[CLI reference#jobhunt diagrams]] · `uv run python scripts/spikes/subgraph_in_node.py`
- Experiments: `max_rounds = 1`; delete the `term` rule; add `tailor_graph` itself as the node and see what you lose.

## ADRs
- [[ADR-024-tailor-evaluator-optimizer]] · [[ADR-025-pdf-and-artifacts]] · [[ADR-026-subgraph-called-from-node]] · [[ADR-027-reversible-masking]]

## Next chapter
→ [[Ch12-browser-nodes]]

## Related
- [[Learn MOC]]
- [[Tailor (subgraph)]]
- [[Artifacts folder]]
- [[LLM-as-judge]]
