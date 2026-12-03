---
type: moc
tags: [jobhunt/moc, jobhunt/learn]
source: docs/learn/glossary.md
aliases: [Terms, Vocabulary]
---

# Glossary

> **Every term from `docs/learn/glossary.md`, in the order you meet it, with a one-line meaning and the vault note that explains it. "(this repo)" marks project-specific terms.**

| Term | Meaning | Note | First used |
|---|---|---|---|
| Graph / `StateGraph` | Builder for a LangGraph program: state schema + nodes + edges; `compile()` makes it runnable | [[StateGraph]] | M0 |
| State | Shared data the graph works on; nodes return partial updates | [[State and reducers]] | M0 |
| Reducer | Combines an update with a key's current value; default replace, `operator.add` appends | [[State and reducers]] | M1 |
| Node | A function `state -> update`, sync or async | [[Nodes and edges]] | M0 |
| Edge | "After A, run B"; `START` and `END` are entry and exit | [[Nodes and edges]] | M0 |
| Conditional edge | A routing function returning the next node; loops point backwards | [[Conditional edges]] | M0 |
| Super-step | One round: ready nodes run in parallel, updates applied together; transactional | [[Super-step]] | M0 |
| Runtime / context | Per-run dependencies via `context_schema`; not checkpointed | [[Runtime context]] | M0 |
| Config | Run plumbing: `thread_id`, `recursion_limit`, `max_concurrency`, callbacks | [[Runtime context]] | M0 |
| Structured output | `with_structured_output(Schema)` returns a validated object | [[Structured output]] | M0 |
| Role (this repo) | Named model slot (`fast`, `smart`, `judge`, `embeddings`) mapped in config | [[Model roles]] | M0 |
| LLM-as-judge | A model that grades another model's output and returns a verdict | [[LLM-as-judge]] | M0 |
| Evaluator–optimizer | Generate → grade → revise in a bounded loop | [[Evaluator-optimizer]] | M0, M5 |
| Workflow patterns | Prompt chaining, routing, parallelization, orchestrator–worker, evaluator–optimizer | [[Workflow vs agent]] | M5 |
| Citations (this repo) | Master-bullet ids a rewritten bullet states, so each claim is checkable | [[Citations]] | M5 |
| Fail closed | If a check can't confirm, treat it as failing | [[Fail closed]] | M5 |
| State mapping | Calling a subgraph inside a node and translating state in and out | [[State mapping]] | M5 |
| Content-addressed | Named by a hash of the content, so rewriting lands in the same place | [[Content-addressed artifacts]] | M5 |
| At most once | A side effect that may be skipped but never repeated | [[At most once]] | M6b |
| Write-ahead record | Durably record what you are about to do before doing it | [[Write-ahead record]] | M6b |
| Partial unique index | A unique index with a `WHERE`: one *blocking* attempt per job | [[Partial unique index]] | M6b |
| Attempt (this repo) | One live submit try in `attempts`, with its status | [[Attempt lifecycle]] | M6b |
| Read-back (this repo) | Reading each filled field from the page; unreadable counts as wrong | [[Read-back]] | M6a |
| Dry run | Every step except the irreversible one; fixed per thread in `mode` | [[Dry run vs live]] | M3, M6a |
| Launch / attach (this repo) | Fresh headless Chrome per form vs your logged-in Chrome over CDP | [[Launch vs attach]] | M6a, M7 |
| Route interception | `page.route`: answer a page's requests from local HTML | [[Route interception]] | M6a |
| Failure snapshot (this repo) | Screenshot + HTML saved when a form step fails | [[Failure snapshot]] | M6a |
| Reversible masking (this repo) | Numbered placeholders replaced before an LLM call and restored after | [[Reversible masking]] | M5 |
| Streaming / `stream_mode` | Results while the graph runs: `updates`, `values`, `messages`, `custom` | [[Stream modes]] | M1, M7, M8 |
| Agent Server / `langgraph dev` | The server hosting graphs listed in `langgraph.json` | [[Agent Server and Studio]] | M0 |
| Studio | Visual debugger for graphs served by an Agent Server | [[Agent Server and Studio]] | M0 |
| LangSmith | Tracing/evaluation service; here always through an anonymizer | [[LangSmith tracing]] | M0 |
| Send | Run a node once per item in parallel; the node gets the payload | [[Send fan-out]] | M1 |
| Map-reduce | `Send` to map, reducer + next node to reduce | [[Send fan-out]] | M1 |
| `max_concurrency` | Most tasks of one super-step running at once | [[max_concurrency]] | M1 |
| Input / output schema | What callers may pass in and what `invoke()` returns | [[Input and output schemas]] | M1 |
| RetryPolicy | Per-node retries with backoff; explicit `retry_on` replaces the default | [[RetryPolicy]] | M1 |
| TimeoutPolicy | Per-attempt cap (`run_timeout` or `idle_timeout`); raises `NodeTimeoutError` | [[TimeoutPolicy]] | M1 |
| Error handler / `NodeError` | Called once a node failed for good; its update replaces the failed one | [[Error handlers]] | M1 |
| CachePolicy / cache backend | Skip a node whose key was seen and replay its update; pure nodes only | [[CachePolicy]] | M2 |
| Custom reducer | Any `(current, update) -> new`, e.g. `add_counts` | [[State and reducers]] | M2 |
| Funnel (this repo) | Cheapest filter first: title → rules → LLM → judge | [[Rules-first funnel]] | M2 |
| Prompt version | Constant bumped on any prompt/schema change; in cache keys and stamps | [[Prompt version]] | M2 |
| Eval set | A small labelled set re-run after every change | [[LangSmith evaluations]] | M2 |
| Example / dataset | One case (inputs + reference outputs); a set of them | [[LangSmith evaluations]] | M10 |
| Target | The system under test; here the production function | [[LangSmith evaluations]] | M10 |
| Evaluator / summary evaluator | Scores one run / a whole run | [[LangSmith evaluations]] | M10 |
| Experiment | One run of a target over a dataset with scores | [[LangSmith evaluations]] | M10 |
| Installed-app OAuth flow | Desktop consent with a local redirect and PKCE (`gmail-login`) | [[ADR-042-gmail-login]] | after M10 |
| Refresh token | Long-lived grant for new access tokens; 7-day expiry while a Google app is "Testing" | [[ADR-042-gmail-login]] | after M10 |
| False-answer rate (this repo) | Share of answers that are wrong or unsupported | [[False-answer rate]] | M10 |
| Saturated eval set | Everything scores 100 %: a regression guard, no longer discriminating | [[Saturated eval set]] | M10 |
| Checkpointer | Saves state after every super-step, per thread | [[Checkpointer]] | M3 |
| Thread | One persisted history; here `job:<id>:<n>` per attempt | [[Threads]] | M3 |
| StateSnapshot | What `aget_state` returns: values, next, interrupts, metadata, config | [[Checkpointer]] | M3 |
| Durability | When checkpoints are written: `exit`, `async`, `sync` | [[Durability]] | M3 |
| Interrupt | Pause with a payload; `Command(resume=)` continues; the node re-runs | [[Interrupts]] | M3 |
| Resume with `None` | `ainvoke(None, config)`: carry on from the last checkpoint | [[Command resume]] | M3 |
| Time travel | Inspect, replay (answers replay too) or fork past checkpoints | [[Time travel]] | M3 |
| Join | `add_edge(["a","b"], "c")`: `c` runs once both finished | [[Joins]] | M3 |
| Lease | Time-limited claim on a thread via a conditional UPDATE | [[Leases]] | M3 |
| Store | Long-term memory shared across threads | [[Store]] | M4 |
| Namespace (Store) | Tuple grouping items, e.g. `("answers", <model>)`; no dots | [[Store]] | M4 |
| Embedding index | Store config for search by meaning (`dims`, `embed`, `text_fields`) | [[Embedding index]] | M4 |
| Long-term vs short-term memory | Store (all threads) vs a thread's own checkpointed state | [[Store]] | M4 |
| Subgraph | A compiled graph used as, or called from, a node | [[Subgraphs]] | M4, M5 |
| xray | `get_graph(xray=1)` draws subgraphs' inner nodes | [[Subgraphs]] | M4 |
| Batched interrupt (this repo) | Fan in every open question, then pause once | [[Batched interrupt]] | M4 |
| Facts file (this repo) | `data/facts.toml`: confirmed facts rules answer from; never sent to an LLM | [[Facts file]] | M4 |
| Tool | A function a model may call; name, docstring and args are what it sees | [[Tools and ToolRuntime]] | M6c |
| Agent / `create_agent` | An LLM looping over tool calls until done | [[create_agent]] | M6c |
| `ToolRuntime` | Injected tool parameter: context, state, store, config, call id | [[Tools and ToolRuntime]] | M6c |
| `ToolStrategy` | Structured output as one more tool that ends the loop | [[ToolStrategy]] | M6c |
| Middleware | Hooks around an agent's model/tool calls (limits, guards) | [[Agent middleware]] | M6c |
| Prompt injection | Read text that tries to instruct the model | [[Prompt injection defence]] | M6c |
| Field key (this repo) | `name:` / `id:` / `label:` key that finds a field after reload | [[Field key]] | M6c |
| Accessible name | The browser's name for a control, in a fixed order | [[Accessible name]] | M6c |
| Hand-off (this repo) | A pause where you apply yourself, then `jobhunt done` | [[Hand-off]] | M6c |
| Idle timeout / heartbeat | Cancel after no progress; `runtime.heartbeat()` is progress | [[Idle timeout and heartbeat]] | M7 |
| Custom stream | `runtime.stream_writer(data)` on `stream_mode="custom"` | [[Custom stream]] | M7 |
| Site source (this repo) | A discover source read in your browser (`site:naukri`) via `scan_site` | [[ADR-035-naukri-scan-in-the-browser]] | M7 |
| Drawer (this repo) | Naukri's question panel after Apply; its last Save applies | [[ADR-036-naukri-apply-after-approval]] | M7 |
| Batch classification | Sorting many items: per-item calls, `abatch`, or several per call | [[Batched classification]] | M8 |
| Cross-talk | One item's facts written on another in a batched answer | [[Batched classification]] | M8 |
| Screen (this repo) | The tracker's rules deciding which mail is read further | [[Rules-first funnel]] | M8 |
| Job progress (this repo) | applied < confirmation < assessment < interview < offer; rejection ends it | [[Job progress stages]] | M8 |
| Daily run (this repo) | `jobhunt run`: graphs called step by step; never submits | [[Daily run]] | M9 |
| Queued decision (this repo) | A console decision stored in `resume_requests` while the lease is held | [[Resume requests queue]] | M9 |
| Background task | Work scheduled after a web response is sent | [[Web console]] | M9 |
| Server-Sent Events (SSE) | An open response sending `data:` lines; the console streams the tracker | [[Web console]] | M9 |
| Agent Server | LangGraph's server for threads, runs, interrupts over HTTP | [[Agent Server and Studio]] | M9 |
| CSRF / DNS rebinding | A foreign page acting on a local server; stopped by a token and a Host check | [[Web console]] | M9 |
| Withdrawn (this repo) | The one automatic "not sent" after a click, with the page's evidence | [[Attempt lifecycle]] | M7 |
| Idempotency | Running a step twice equals running it once | [[At most once]] | M1, M6b |
| ADR | Architecture Decision Record | [[Decisions MOC]] | — |

## Related
- [[Learn MOC]]
- [[Concepts MOC]]
- [[Decisions MOC]]
- [[Ch00-roadmap]]
