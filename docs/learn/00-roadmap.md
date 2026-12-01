# 00 — Roadmap: what you build, and what each step teaches

This project rebuilds a working, rules-only job-application pipeline on
LangGraph, one milestone at a time. Each milestone ends with something you can
run, tests, a chapter in `docs/learn/`, and decision records in
`docs/decisions/`. Read the chapter, run the "try it" commands, then move on.

## The milestones

| # | You build | LangGraph / LangChain concepts | Chapter(s) |
|---|---|---|---|
| **M0** ✅ | Project setup, model roles, budget, privacy guards, a JD-summary graph with a judge loop | `StateGraph`, nodes, edges, conditional edges, loops, runtime context, structured output, LLM-as-judge, Studio, LangSmith | [01](01-langgraph-mental-model.md), [02](02-tooling.md) |
| **M1** ✅ | **Discover** graph: fetch every ATS board and feed in parallel, record each source's health, find new boards | `Send` (map-reduce), reducers, `max_concurrency`, input/output schemas, `RetryPolicy`, `TimeoutPolicy`, node error handlers, errors as data | [03](03-parallelism.md), [04](04-reliability.md) |
| **M2** ✅ | **Triage** graph: rules first, then LLM fit (facts → code verdict), judge on borderline cases | structured output, three fan-outs with routing, custom reducers, `CachePolicy` + `SqliteCache`, budget as an exception, model roles, LLM-as-judge, a labelled eval set | [05](05-llm-nodes.md), [06](06-models-judges-cost.md) |
| **M3** ✅ | **Application thread** per job attempt, paused for your review and approval, resumed from any process | checkpointers (`AsyncSqliteSaver`), threads, durability, crash recovery, time travel (replay vs fork), `interrupt()` with `response_schema`, `Command(resume=)`, parallel branches + join, leases | [07](07-checkpoints-threads.md), [08](08-interrupts.md) |
| **M4** ✅ | **Answer bank**: every form question answered from your facts, your past answers or a checked LLM proposal; the rest asked in one pause | the `Store` (long-term memory) with an embedding index, namespaces, subgraphs with input/output schemas, an interrupt inside a subgraph, one batched interrupt after a `Send` fan-in | [09](09-store-memory.md), [10](10-subgraphs.md) |
| **M5** ✅ | **Tailor** subgraph: an LLM rewrites, code rules + a judge check every claim against your master résumé, failing items revert; PDF via headless Chrome | the five workflow patterns, evaluator-optimizer (cited drafts, rules-first evaluation, bounded loop, fail-closed end), a subgraph called from a node with state mapping, reversible masking | [11](11-workflow-patterns.md) |
| **M6a** ✅ | Portals: fill a Greenhouse form for real in a **dry run**, read every field back, screenshot; the form as read back goes into the approval | the browser as an injected dependency, side effects in their own node, errors as data vs raised, launch vs CDP attach, a cross-process lock, fail-closed read-back, testing with `page.route` | [12](12-browser-nodes.md) |
| **M6b** ✅ | Portals: **live submit** after your approval: write-ahead attempts, gates, a refill that must match what you approved, emailed security codes, "did it go through?" | nodes that run twice, at-most-once side effects, write-ahead records, database-enforced invariants, permission in context vs mode in state, a human for the unknown | [13](13-side-effects.md) |
| **M6c** ✅ | Portals: **other ATS forms read from the page** (Lever, Ashby, Workable...), the **form agent** for forms code cannot read, and a **hand-off** pause when you apply yourself | `create_agent`, tools with `ToolRuntime`, structured output as a tool (`ToolStrategy`), middleware (call limits, a `wrap_tool_call` guard), prompt injection and capability limits, an agent inside a node (`checkpointer=False`, `durability="exit"`) | [14](14-agents.md) |
| **M7** ✅ | **Naukri**: searched in your logged-in Chrome as a discover source; applied to after your approval, its question drawer answered only from what you approved or confirmed, anything else back to you | a long node with `idle_timeout` + `runtime.heartbeat()`, the `custom` stream (`runtime.stream_writer`), one `Send` fan-out to different nodes, a loop back to an interrupt through a second copy of a subgraph (why not through a join), a click that may itself be the side effect, "not sent" only with the site's evidence | [04](04-reliability.md) §7, [08](08-interrupts.md) §8, [12](12-browser-nodes.md) §7, [13](13-side-effects.md) §10 |
| **M8** ✅ | **Tracker** graph over Gmail: rules screen the inbox, an LLM sorts application mail in checked batches, code ties it to your application, and each job's stage moves on | rules before the model, several items per LLM call (vs one call each, vs `abatch`), checking a batch answer (ids, quotes, re-ask alone), `Send` over batches, stream modes (`updates` per task as it finishes, `custom`, `messages`), privacy for mail | [15](15-classification-streaming.md) |
| **M9** ✅ | **Daily run + web console**: `jobhunt run` calls the graphs step by step within the day's caps and says what needs you; `jobhunt console` answers every pause in a browser; a Windows scheduled task | a runner that calls graphs vs one graph of graphs, a time limit per step, leases between processes and a queue for the loser (never a live approval), resuming a thread from a web request (background tasks), Server-Sent Events from `astream`, your own server vs LangGraph's Agent Server, a local page that can send an application | [16](16-serving-graphs.md) |
| **M10** ✅ | **Evaluations + polish**: three suites of fictional labelled cases (fit, answer proposals, mail sorting) run through LangSmith's evaluator API on the production code; a portfolio README and a system diagram | datasets, targets and evaluators, code evaluators vs LLM judges, metrics that follow the cost of a mistake, repetitions, `aevaluate` locally (and what still tried to upload) or as LangSmith experiments, regressions between runs, saturated sets | [17](17-evaluating-llm-systems.md) |

## How to read each chapter

Every chapter has the same shape:

1. **The problem** — what the pipeline needs at this point.
2. **The concept** — the LangGraph idea that solves it, with links to the official docs.
3. **In this repo** — the exact files and functions, so you can read real code.
4. **Gotchas we hit** — things that went wrong or surprised us while building it.
5. **Try it** — commands to run and small experiments to change.

## Workflows vs agents (the big picture)

The LangGraph docs draw a line between **workflows** (you decide the steps; code
paths are fixed) and **agents** (an LLM decides the next step in a loop with
tools) — see [Workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents).

This project is deliberately **mostly workflow**: searching, filtering and
submitting must be predictable and auditable. LLMs appear as *nodes inside* the
workflow (score a job, rewrite a bullet, judge a summary), and there is exactly
one real agent: the form agent in M6c, for application forms no deterministic
filler understands. [ADR-002](../decisions/ADR-002-hybrid-workflow.md) explains why;
[ADR-033](../decisions/ADR-033-form-agent-constrained-reader.md) why it only *reads*.
