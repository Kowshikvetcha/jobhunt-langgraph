# Glossary

Terms in the order you meet them. "(M3)" marks where the project first uses it.

| Term | Meaning |
|---|---|
| **Graph / `StateGraph`** | The builder for a LangGraph program: a state schema plus nodes and edges. `compile()` turns it into a runnable. |
| **State** | The shared data a graph works on, defined by a schema (`TypedDict`). Each node returns a partial update. |
| **Reducer** | The function that combines an update with the existing value of a state key. Default: replace. `Annotated[list, operator.add]` appends. (M1) |
| **Node** | A function `state -> update`. May be sync or async; may take `runtime` / `config`. |
| **Edge** | "After node A, run node B." `START` and `END` are the entry and exit. |
| **Conditional edge** | A routing function `state -> next node name`. Loops are conditional edges pointing backwards. |
| **Super-step** | One round of execution: all ready nodes run (in parallel), then their updates are applied together. Transactional. |
| **Runtime / context** | Per-run dependencies (`context_schema`), read in a node via `runtime.context`. Not checkpointed. |
| **Config** | Run plumbing: `configurable.thread_id`, `recursion_limit`, `max_concurrency`, callbacks. |
| **Structured output** | `model.with_structured_output(Schema)`: the model returns a validated object. |
| **Role** (this repo) | A named model slot (`fast`, `smart`, `judge`, `embeddings`) mapped to a `provider:model` string in config. |
| **LLM-as-judge** | A model that evaluates another model's output and returns a verdict (and feedback). |
| **Evaluator–optimizer** | Workflow pattern: generate → evaluate → revise in a bounded loop. (M0 toy, M5 for real) |
| **Streaming / `stream_mode`** | Getting results while the graph runs: `updates` (per-node changes), `values` (full state), `messages` (LLM tokens), `custom`. |
| **Agent Server / `langgraph dev`** | The server that hosts graphs listed in `langgraph.json`; Studio talks to it. |
| **Studio** | Visual debugger for graphs served by an Agent Server. |
| **LangSmith** | LangChain's tracing/evaluation service. Here always used through an anonymizer. |
| **Send** | Return `Send("node", payload)` objects from a conditional edge to run a node once per item, in parallel (map-reduce). (M1) |
| **RetryPolicy / CachePolicy** | Per-node automatic retries and result caching. (M1, M2) |
| **Checkpointer** | Saves the state after every super-step, per thread (`AsyncSqliteSaver`). Enables pause/resume, crash recovery and time travel. (M3) |
| **Thread** | One persisted execution history, identified by `thread_id`. Here: one per job application attempt. (M3) |
| **Durability** | When checkpoints are written: `"exit"`, `"async"` or `"sync"`. (M3) |
| **Interrupt** | `interrupt(payload)` pauses a thread and hands `payload` to a human; `Command(resume=value)` continues it. (M3) |
| **Time travel** | Inspect past checkpoints (`get_state_history`) and replay or fork from one. (M3) |
| **Store** | Long-term memory shared across threads (namespaced key–value, optional vector search). Our answer bank. (M4) |
| **Subgraph** | A compiled graph used as a node of another graph. (M4, M5) |
| **Tool** | A function a model may choose to call (`@tool`). (M6c) |
| **Agent / `create_agent`** | An LLM in a loop that calls tools until it decides it is done. (M6c) |
| **Middleware** | Hooks around an agent's model/tool calls (limits, human approval, summarization). (M6c) |
| **Idempotency** | Running a step twice has the same effect as once. Required for anything with side effects, because retries and resumes re-run whole nodes. (M6b) |
| **ADR** | Architecture Decision Record: a short document recording one decision, its alternatives and trade-offs (`docs/decisions/`). |
