---
type: adr
tags: [jobhunt/adr, jobhunt/answers, jobhunt/application]
source: docs/decisions/ADR-023-answers-subgraph.md
milestone: M4
aliases: [ADR-023, "ADR 023", Answers subgraph decision]
---

# ADR-023: Answers are a subgraph of the application thread, with one batched pause after the fan-in

> **`builder.add_node("answers", build_answers().compile())`, parallel with `tailor`; input `{job_id, job, channel}`, output `{answers}`; questions resolved in parallel with `Send`, then one `ask_you` interrupt with every open question.**

## Status
Accepted · **M4** · 2026-11-29

## Context
- Answering a form is its own workflow: fetch the form, resolve each question, ask you for the rest, save.
- It must wait for you inside an attempt (which may also be waiting on its résumé branch), resume from any process, and be reusable by the Naukri channel (M7). A form can leave several questions open.

## Decision
- **Option 3:** a compiled subgraph added as a node, compiled **without** a checkpointer, with input/output schemas; parallel with `tailor`, joined downstream.
- `resolve` never pauses; `ask_you` interrupts **once** with every open question (`response_schema=QuestionsReply`) and re-asks with per-question errors until every answer fits.
- `abandon` in the reply (`jobhunt reject`) ends the attempt as `rejected_at_questions`.
- The answers summary (label, answer, source, status per item) is part of the approval packet and its hash.
- `GRAPH_VERSION` bumped to `application-v2`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Nodes directly in the application graph | per-question state clutters every checkpoint; can't test or open in Studio alone |
| A separate top-level graph and thread | two threads per attempt to keep in step |
| **Compiled subgraph as a node, one pause after the fan-in** (chosen) | own graph, shared thread, one conversation |
| As above, but each `Send` task pauses | several interrupts per super-step; you answer in fragments |

## Consequences / trade-offs
- One answer per form from you, validated as a whole.
- On resume nothing finished is repeated: neither the `resolve` tasks (no new LLM calls) nor the parallel `tailor` branch.
- The subgraph shares the parent's checkpointer, store and context; the driver reads its pause like any other (`next == ("answers",)`).
- Studio and `jobhunt diagrams` show it alone (`answers`) and expanded inside the application (`application_xray`).

## Where in the code
- [[answers-graph]] · [[answers-nodes]] · [[answers-state]]
- [[apply-graph]] — the node, the join
- [[apply-driver]] — `answer_questions` resumes the parent
- [[Test suite#test_answers_flow.py]]

## Concepts
- [[Subgraphs]] · [[Input and output schemas]] · [[Batched interrupt]]
- [[Send fan-out]] · [[Joins]] · [[Interrupts]]

## Related ADRs
- [[ADR-018-thread-per-attempt]] — why pauses need top-level threads
- [[ADR-020-approval-binding]] — answers in the packet hash
- [[ADR-026-subgraph-called-from-node]] — the other subgraph style
- [[ADR-036-naukri-apply-after-approval]] — `answers_again`, a second copy

## Related
- [[Decisions MOC]]
- [[Ch10-subgraphs]]
- [[Answers (subgraph)]]
- [[Application (graph)]]
- [[CLI reference#jobhunt answer]]
