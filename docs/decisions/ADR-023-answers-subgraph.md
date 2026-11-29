# ADR-023: Answers are a subgraph of the application thread, with one batched pause after the fan-in

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M4

## Context
Answering a form is its own workflow: fetch the form, resolve each question,
ask you for the rest, save. It must wait for you inside an application attempt
(which may also be waiting on its résumé branch), resume from any process, and
be reusable by the Naukri channel (M7). A form can leave several questions
open at once.

## Options considered
1. **Nodes directly in the application graph.** Its per-question state would clutter every application checkpoint, and it could not be tested or opened in Studio on its own.
2. **A separate top-level graph with its own thread**, started by a node. Two threads per attempt to keep in step; the application would have to poll or be resumed by the other.
3. **A compiled subgraph added as a node**, compiled without a checkpointer, with input/output schemas; questions resolved in parallel (`Send`) and asked in **one** pause after the fan-in.
4. As 3, but each `Send` task pauses for its own question. Several interrupts per super-step; you answer in fragments.

## Decision
Option 3.
- `builder.add_node("answers", build_answers().compile())` in the application graph; parallel with `tailor`, joined at `prepare`.
- Input schema `{job_id, job, channel}`, output schema `{answers}`; everything else stays inside.
- `resolve` never pauses; `ask_you` interrupts once with every open question (`response_schema=QuestionsReply`) and re-asks with per-question errors until every answer fits.
- `abandon` in the reply (`jobhunt reject`) ends the attempt as `rejected_at_questions`.
- The answers' summary (each item's label, answer, source, status) is part of the approval packet and its hash (ADR-020).
- `GRAPH_VERSION` bumped to `application-v2`.

## Consequences
- One answer per form from you, validated as a whole.
- On resume, finished work is not repeated: neither the `resolve` tasks (no new LLM calls) nor the parallel `tailor` branch.
- The subgraph shares the parent's checkpointer, store and context; the driver and CLI read its pause like any other (`next == ("answers",)`).
- Studio and `jobhunt diagrams` show it alone (`answers`) and expanded inside the application (`application_xray`).

## Links
- https://docs.langchain.com/oss/python/langgraph/use-subgraphs
- `src/jobhunt/answers/graph.py`, `src/jobhunt/answers/nodes.py`, `src/jobhunt/apply/graph.py`
- `tests/test_answers_flow.py`, `docs/learn/10-subgraphs.md`, `scripts/spikes/store_subgraph.py`
