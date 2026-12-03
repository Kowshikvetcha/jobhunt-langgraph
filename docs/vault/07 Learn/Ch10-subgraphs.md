---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/answers]
source: docs/learn/10-subgraphs.md
milestone: M4
aliases: ["Chapter 10", "10 — Subgraphs"]
---

# Ch10 — Subgraphs: a graph as a node, and one pause for many questions

> **The answers workflow is its own compiled graph added as a node of the application: input/output schemas decide what crosses, it runs on the parent's checkpointer/store/context, and it asks you once, after the fan-in.**

## The problem
Answering a form has its own working state the application never needs. It should be its own graph (tested and opened alone, reused by Naukri), live inside the application thread (its pause is the application's pause), and be **one conversation** — 26 questions must not mean seven pauses.

```mermaid
flowchart LR
    load_job --> tailor & answers
    subgraph answers [answers subgraph]
        collect_questions -- "Send x N" --> resolve
        resolve --> ask_you{{"ask_you: ONE pause"}}
        ask_you --> save
    end
    tailor --> prepare
    answers --> prepare --> approve{{approve}}
```

## Concepts taught
- [[Subgraphs]] — a compiled graph is a runnable: `add_node("answers", build_answers().compile())`.
- [[Input and output schemas]] — `AnswersInput {job_id, job, channel}`, `AnswersOutput {answers}`; working keys never reach the parent.
- Parent plumbing — compiled **without** a checkpointer, saved in the parent's thread under namespace `answers:<task id>`; `runtime.store` and `runtime.context` are the parent's.
- A pause inside pauses the parent — `aget_state(...).next == ("answers",)`; resume **the parent**; finished `resolve` tasks and the parallel `tailor` branch don't re-run.
- [[Batched interrupt]] — decide in parallel, ask in one place: `resolve` never pauses, `ask_you` runs once after the fan-in.
- Validating many answers — wrong *shape* raises; wrong *values* re-ask the same pause with per-question errors; `abandon` ends as `rejected_at_questions`.
- `GRAPH_VERSION` → `application-v2` so older paused threads can be spotted.

## A real form
A 26-question data-engineering form: 15 from facts, 2 skills named on the profile, 2 résumé/acknowledgement, **7 asked in one pause** (before two fixes, 10).

## In this repo
- [[answers-graph]] — schemas, fan-out, one pause
- [[answers-state]] — `AnswersInput` / `AnswersOutput` / `AnswersState`, `QuestionsReply`
- [[answers-nodes]] — `collect_questions`, `route_questions`, `resolve_question`, `ask_you` (`_validate`), `save`
- [[answers-questions]] — reading a Greenhouse form
- [[apply-graph]] — the node, the join, `route_after_prepare`
- [[apply-driver]] — `answer_questions`, `decide`
- [[Test suite#test_answers_flow.py]] · graph: [[Answers (subgraph)]]

## Gotchas we hit
- Code before `interrupt()` re-runs — `ask_you` only builds the payload; `save` writes.
- **No questions, no pause** — `ask_you` returns without `interrupt()`.
- **Budget mid-fan-out** — that question becomes an `ask`, not a failed run.
- **Subgraph diagrams** — `get_graph(xray=1)` ids like `answers\3asave` break some Mermaid renderers; `jobhunt diagrams` rewrites them.
- **A partial `--set` used to prompt for the rest** and aborted without a keyboard; now the graph's own validation re-asks.

## Try it
- [[CLI reference#jobhunt apply]] · [[CLI reference#jobhunt review]] · [[CLI reference#jobhunt answer]] (`--set key=value`) · [[CLI reference#jobhunt reject]] · [[CLI reference#jobhunt diagrams]]
- Experiments: move `interrupt()` into `resolve_question`; print `aget_state(cfg, subgraphs=True)`; give the subgraph its own `InMemorySaver` and see what's lost across processes.

## ADRs
- [[ADR-023-answers-subgraph]] · [[ADR-018-thread-per-attempt]]

## Next chapter
→ [[Ch11-workflow-patterns]]

## Related
- [[Learn MOC]]
- [[Answers (subgraph)]]
- [[Application (graph)]]
- [[Joins]]
