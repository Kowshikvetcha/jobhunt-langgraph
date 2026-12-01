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
| **Evaluator–optimizer** | Workflow pattern: one LLM generates, an evaluator grades, findings go back for a revision, in a bounded loop. (M0 toy; M5 `tailor`, with code rules before the judge) |
| **Workflow patterns** | The docs' five fixed-path patterns: prompt chaining, routing, parallelization, orchestrator–worker, evaluator–optimizer. An agent is the alternative where the model picks the next step. (M5, chapter 11) |
| **Citations** (this repo) | Ids of the master-résumé bullets a rewritten bullet states (`sources: ["r1.b2"]`), returned in structured output so code and the judge can check each claim against one or two lines. (M5) |
| **Fail closed** | When a check cannot confirm something, treat it as failing: a judge's missing verdict fails the item; a failing item reverts to your wording. (M5) |
| **State mapping** | Calling a subgraph from inside a node and translating parent state to its input and its output back, when the two graphs share no keys. (M5) |
| **Content-addressed** | Named by a hash of the content: a résumé's folder is its Markdown's SHA-256 prefix, so writing it again rewrites the same files. (M5) |
| **At most once** | A side effect that may be skipped but never repeated: the click is recorded before it happens, and anything uncertain goes to a person instead of a retry. (M6b) |
| **Write-ahead record** | Writing (durably) what you are about to do before doing it, so a crash in between leaves evidence. The `submit_clicked` row. (M6b) |
| **Partial unique index** | A SQLite unique index with a `WHERE` clause: unique only among rows that match it — here, one *blocking* attempt per job. (M6b) |
| **Attempt** (this repo) | One live submit try, in the `attempts` table: started, not_sent, submit_clicked, submit_unconfirmed, confirmed. (M6b) |
| **Read-back** (this repo) | After filling a form, reading each field's value from the page and comparing it with what was approved; a field that cannot be read counts as wrong. (M6a) |
| **Dry run** | Every step of an application except the irreversible one: the form is filled and read back, never submitted. Fixed per thread in `mode`. (M3, M6a) |
| **Launch / attach** (this repo) | The two browser modes: start a fresh headless Chrome per form, or connect to the logged-in automation Chrome over CDP (Chrome DevTools Protocol). Naukri always attaches (`page(attach=True)`). (M6a, M7) |
| **Route interception** | Playwright's `page.route`: answer a page's requests yourself, so tests run real browser code against local HTML. (M6a) |
| **Failure snapshot** (this repo) | Screenshot + HTML of the page saved when a form step fails, under `state/artifacts/snapshots/`. (M6a) |
| **Reversible masking** (this repo) | Private values replaced by numbered placeholders (`[private-1]`) before an LLM call and restored in its output (`core.pii.Masker`). (M5) |
| **Streaming / `stream_mode`** | Getting results while the graph runs: `updates` (per-node changes; a parallel task's as soon as it finishes), `values` (full state), `messages` (LLM tokens), `custom`. Several modes at once yield `(mode, chunk)`. (M1, M7, M8) |
| **Agent Server / `langgraph dev`** | The server that hosts graphs listed in `langgraph.json`; Studio talks to it. |
| **Studio** | Visual debugger for graphs served by an Agent Server. |
| **LangSmith** | LangChain's tracing/evaluation service. Here always used through an anonymizer. |
| **Send** | Return `Send("node", payload)` objects from a conditional edge to run a node once per item, in parallel (map-reduce). The node receives the payload, not the state. (M1) |
| **Map-reduce** | Run one task per item in parallel (map: `Send`), then combine the results in one place (reduce: a reducer plus the next node, which runs once after every task). (M1) |
| **`max_concurrency`** | Run config: the most tasks of one super-step that run at the same time. (M1) |
| **Input / output schema** | `StateGraph(State, input_schema=..., output_schema=...)`: what callers may pass in and what `invoke()` returns; the full state stays internal. (M1) |
| **RetryPolicy** | Per-node automatic retries with backoff; `retry_on` says which exceptions are worth retrying. An explicit `retry_on` replaces the default rule. (M1) |
| **TimeoutPolicy** | Per-node time cap per attempt (`run_timeout`, or `idle_timeout` refreshed by progress). Raises `NodeTimeoutError`. (M1) |
| **Error handler / `NodeError`** | `add_node(..., error_handler=fn)`: called once a node has failed for good, with the failed task's input and a `NodeError`; its update replaces the failed one. Runs as a hidden node with no edges. (M1) |
| **CachePolicy / cache backend** | `add_node(..., cache_policy=CachePolicy(key_func, ttl))` + `compile(cache=SqliteCache(...))`: a node whose key was seen before is skipped and its stored update replayed. Only safe for pure nodes; exceptions are never cached. (M2) |
| **Custom reducer** | Any `(current, update) -> new` function in `Annotated[type, fn]`, e.g. `add_counts` that sums dicts per key. (M2) |
| **Funnel** (this repo) | Cheapest filter first: title regex → other rules → LLM → judge, each stage seeing only what the previous one passed. (M2) |
| **Prompt version** | A constant (`PROMPT_VERSION`) bumped whenever a prompt or schema changes; part of cache keys and verdict stamps so old answers are not reused. (M2) |
| **Eval set** | A small labelled set of inputs with expected outputs, re-run after every prompt or model change (`jobhunt eval-triage`). (M2; LangSmith datasets in M10) |
| **Example / dataset** | One evaluation case: `inputs` and reference `outputs`; a dataset is a set of them (a LangSmith dataset, or a local list). (M10) |
| **Target** | The system under test in an evaluation: called with an example's inputs. Here, the production function itself (`assess_case`, `propose_and_check`, `sort_texts`). (M10) |
| **Evaluator / summary evaluator** | A function scoring one run, `(outputs, reference_outputs) -> score`; a summary evaluator scores a whole run (accuracy, a rate). (M10) |
| **Experiment** | One run of a target over a dataset with its scores; LangSmith keeps them to compare. `aevaluate(..., upload_results=False)` runs one locally. (M10) |
| **Installed-app OAuth flow** | How a desktop program gets a Google token: your browser shows the consent page, then redirects to a one-off server on 127.0.0.1 with a code the program swaps for tokens (PKCE protects the code). `jobhunt gmail-login`. |
| **Refresh token** | The long-lived part of an OAuth grant, used to get short-lived access tokens without asking you again; requested with `access_type=offline`. Expires after 7 days while a Google app is in "Testing". |
| **False-answer rate** (this repo) | The share of questions answered where the answer is wrong or unsupported: the costly error, measured apart from accuracy. (M10) |
| **Saturated eval set** | A set every candidate scores 100 % on: still a regression guard, no longer able to tell good from better. (M10) |
| **Checkpointer** | Saves the state after every super-step, per thread (`AsyncSqliteSaver` on `state/checkpoints.db`). Enables pause/resume, crash recovery and time travel. (M3) |
| **Thread** | One persisted execution history, identified by `thread_id`. Here: one per job application attempt, `job:<id>:<n>`. (M3) |
| **StateSnapshot** | What `aget_state(config)` returns: `values`, `next` (nodes to run), `interrupts`, `metadata`, `config` (with `checkpoint_id`). (M3) |
| **Durability** | When checkpoints are written: `"exit"`, `"async"` (default) or `"sync"` (before the next step; used for applications). (M3) |
| **Interrupt** | `interrupt(payload, response_schema=Model)` pauses a thread and hands `payload` to a human; `Command(resume=value)` continues it. The paused node re-runs from its start. (M3) |
| **Resume with `None`** | `ainvoke(None, config)`: no new input, carry on from the last checkpoint (crash recovery). (M3) |
| **Time travel** | Inspect past checkpoints (`aget_state_history`); **replay** from one (recorded answers replay too) or **fork** with `aupdate_state` (a new branch). (M3) |
| **Join** | `add_edge(["a", "b"], "c")`: `c` runs once both `a` and `b` have finished. (M3) |
| **Lease** | A time-limited claim on a thread, taken with a conditional SQL UPDATE, so two processes never advance it at once. (M3) |
| **Store** | Long-term memory shared across threads: JSON documents under a namespace and key, with optional search by meaning. Given to `compile(store=...)`, read in nodes as `runtime.store`. Our answer bank (`state/store.db`). (M4) |
| **Namespace** (Store) | A tuple of strings grouping Store items, like a folder: `("answers", <embedding model>)`. Labels may not contain `.`. (M4) |
| **Embedding index** | The Store's config for search by meaning: `dims`, `embed` (an `Embeddings` model) and the fields to embed (`text_fields` for the SQLite store). `asearch(ns, query=...)` returns items with a similarity score. (M4) |
| **Long-term vs short-term memory** | Short-term: a thread's own state, saved by the checkpointer. Long-term: the Store, shared by every thread. (M4) |
| **Subgraph** | A compiled graph used as a node of another graph. Compiled without a checkpointer, it is saved in the parent's thread; its input/output schemas decide which keys cross over; an interrupt inside it pauses the parent. It can also be CALLED from inside a node (M5: tailor), with explicit state mapping. (M4, M5) |
| **xray** | `get_graph(xray=1)`: draw a graph with its subgraphs' own nodes inside them. (M4) |
| **Batched interrupt** (this repo) | Collect every open question first (fan-in), then pause once with all of them, instead of pausing in each parallel task. (M4) |
| **Facts file** (this repo) | `data/facts.toml`: confirmed answers about you (identity, work, authorization, salary, self-identification, skill years) that rules answer from; never sent to an LLM. (M4) |
| **Tool** | A function a model may choose to call (`@tool`): its name, docstring and arguments are what the model sees. (M6c) |
| **Agent / `create_agent`** | An LLM in a loop that calls tools until it decides it is done. `create_agent` builds that loop as a LangGraph graph (model node ↔ tools node). (M6c) |
| **`ToolRuntime`** | A parameter LangChain injects into a tool (the model never fills it): the run's `context`, `state`, `store`, `config`, `tool_call_id`. Our tools reach the live page through it. (M6c) |
| **`ToolStrategy`** | Structured output for an agent as one more tool: calling it ends the loop with `structured_response`. (`ProviderStrategy` uses the provider's JSON mode instead.) (M6c) |
| **Middleware** | Hooks around an agent's model/tool calls: call limits, a guard (`wrap_tool_call`), human approval, summarization. (M6c) |
| **Prompt injection** | Text the model reads (a web page, an email) that tries to give it instructions. Defended here by capability (no harmful tool), no free text in the output, and checking every claim. (M6c) |
| **Field key** (this repo) | How a form field is found again after a reload: `name:<name>`, else `id:<stable id>`, else `label:<text>`. The question's id on non-Greenhouse forms. (M6c) |
| **Accessible name** | The name a browser gives a control for assistive technology, in a fixed order: `aria-labelledby`, `aria-label`, `<label>`, ... The reader follows it. (M6c) |
| **Hand-off** (this repo) | A pause for a form nothing here should fill: you apply yourself and answer `jobhunt done <#> applied|skipped`. (M6c) |
| **Idle timeout / heartbeat** | `TimeoutPolicy(idle_timeout=..., refresh_on="heartbeat")`: a node is cancelled after this long without progress, and `runtime.heartbeat()` is the progress. For long nodes a fixed `run_timeout` cannot fit (the Naukri scan). (M7) |
| **Custom stream** | `runtime.stream_writer(data)` in a node emits `data` on `stream_mode="custom"`; ask for several modes and `astream` yields `(mode, chunk)`. (M7) |
| **Site source** (this repo) | A discover source read in your logged-in browser instead of over HTTP (`site:naukri`), sent to its own node, `scan_site`. (M7) |
| **Drawer** (this repo) | Naukri's chat panel that asks a recruiter's questions after Apply, one at a time; its last Save applies. (M7) |
| **Batch classification** | Sorting many items with an LLM: one call each (`Send`), `model.abatch(...)` (many calls in one node), or several items per call (cheaper; check for left-out items and cross-talk). The tracker sends batches of 6 per call. (M8) |
| **Cross-talk** | In a several-items-per-call answer, one item's facts written on another. Caught by requiring a quote from that very item. (M8) |
| **Screen** (this repo) | The tracker's rules over sender, subject and snippet that decide whether a mail is read further; ignored mail is never downloaded. (M8) |
| **Job progress** (this repo) | Where a sent application stands from its mail: applied < confirmation < assessment < interview < offer; a rejection ends it. `jobhunt progress`. (M8) |
| **Daily run** (this repo) | `jobhunt run`: plain Python that calls the graphs in order (discover, triage, continue, apply, requests, track), each step under its own time limit, its outcome recorded in state/run_status.json. Never submits. (M9) |
| **Queued decision** (this repo) | A decision made in the console while another process held the thread's lease, stored in `resume_requests` and applied by the daily run. A live approval is never queued. (M9) |
| **Background task** | Work a web handler schedules to run after its response is sent (FastAPI `BackgroundTasks`): the console resumes a thread that way, so a page never waits minutes. (M9) |
| **Server-Sent Events (SSE)** | A response that stays open and sends `data: ...` lines; the browser's `EventSource` receives each. The console streams the tracker's `astream` this way. (M9) |
| **Agent Server** | LangGraph's server for graphs (behind `langgraph dev` and deployments): threads, runs, interrupts and streaming over HTTP. This repo serves its own small console instead (ADR-040). (M9) |
| **CSRF / DNS rebinding** | Ways a page on another site makes your browser act on a local server: posting a form to it, or a domain that resolves to 127.0.0.1. Stopped by a form token and a Host check. (M9) |
| **Withdrawn** (this repo) | `attempts.withdrawn()`: a recorded Naukri click turned into "not sent" because the drawer was closed before its Save AND the job page offers Apply again. The one automatic "not sent" after a click. (M7) |
| **Idempotency** | Running a step twice has the same effect as once. Required for anything with side effects, because retries and resumes re-run whole nodes. (M1 job upserts; M6b submits) |
| **ADR** | Architecture Decision Record: a short document recording one decision, its alternatives and trade-offs (`docs/decisions/`). |
