---
type: script
tags: [jobhunt/script, jobhunt/testing]
source: scripts/spikes/, tests/test_spike_agent_in_node.py
milestone: M0
aliases: [scripts/spikes, spike scripts]
---

# Spikes

> **Small throwaway scripts that answer one question about LangGraph or Windows by running it, before production code depends on the answer. Each prints its findings; the docstring records the answer and the library versions it was checked on.**

Run any of them with `uv run python scripts/spikes/<file>.py`. Ruff's `ASYNC` rules are switched off for this folder (blocking calls are fine in a one-shot script; see [[config-pyproject]]). The findings were checked on langgraph 1.2.24 and langgraph-checkpoint-sqlite 3.1.3, the versions in `uv.lock`.

| Spike | Milestone | Settled |
|---|---|---|
| `win_playwright_cdp.py` | M0 | CDP attach + headless PDF on Windows |
| `win_uvicorn_playwright.py` | M0 | Playwright inside uvicorn |
| `send_retry_error_handler.py` | M1 | Send + retry + timeout + error handler |
| `cache_policy_send.py` | M2 | CachePolicy on Send tasks |
| `interrupt_resume.py` | M3 | interrupts across processes, replay vs fork |
| `store_subgraph.py` | M4 | Store search + interrupt inside a subgraph |
| `subgraph_in_node.py` | M5 | a subgraph called from a node |

## cache_policy_send.py

- **Question:** with a `CachePolicy` on a node fanned out with `Send`: is the cache key taken from each task's own payload? Is a cached task skipped while its update still goes through the reducer? Is a task that raised (and was turned into data by the error handler) cached? Does `SqliteCache` persist across separately compiled graphs?
- **Finding:** yes, yes, **no**, yes. Errors and handler results are never cached, so a "budget exhausted" result cannot be frozen in the cache.
- **Gotcha:** `SqliteCache` has no `close()`; on Windows its file stays locked until the object is garbage-collected.
- **Used by:** the triage LLM cache. See [[CachePolicy]], [[LLM cache database]], [[ADR-015-llm-cache]], [[Ch06-models-judges-cost]], [[triage-graph]].

## interrupt_resume.py

- **Question:** what do `ainvoke` and `aget_state` show after an `interrupt`? Can another process resume with `Command(resume=...)`? Does the interrupted node run again from its start? What happens with an invalid resume against `response_schema`? Do two branches join with `add_edge(["b","c"], "d")`? What does history look like with `durability="sync"`? Can you fork from an old checkpoint and delete a thread?
- **Finding:** the output carries `__interrupt__` and the state shows `next=("ask",)`. A new connection and a newly compiled graph resume the thread. The node runs again from its start (3 runs for one decision), so code before `interrupt()` must be safe to repeat. An invalid resume raises `ValidationError`, saves nothing, and the thread keeps waiting. The join works. There are 6 checkpoints, newest first. Re-running from the waiting checkpoint **replays** the recorded answer; a real fork needs `aupdate_state` first. `adelete_thread` removes every checkpoint.
- **Used by:** [[Application (graph)]] and [[apply-driver]]. See [[Interrupts]], [[Command resume]], [[Time travel]], [[Joins]], [[ADR-018-thread-per-attempt]], [[Ch07-checkpoints-threads]], [[Ch08-interrupts]].

## send_retry_error_handler.py

- **Question:** does a failing `Send` task stop its siblings or the run? Is the error handler called once, after the retries? Does it receive the task's own payload? Is a node timeout retried? Is an exception not in `retry_on` handled with no retry? If every task fails, does the node after the fan-out still run? Does a handler's `Command(goto=...)` run that node exactly once?
- **Finding:** no; yes; yes; a timeout is retried only if `NodeTimeoutError` is in `retry_on` (an explicit `retry_on` replaces the default, which does retry it); yes; **no**, unless the handler routes there itself; yes.
- **Used by:** [[Discover (graph)]]. See [[RetryPolicy]], [[TimeoutPolicy]], [[Error handlers]], [[Errors as data]], [[ADR-012-fan-out-failures]], [[Ch04-reliability]].

## store_subgraph.py

- **Question:** does `AsyncSqliteStore` with an embedding index find a saved answer for a differently worded question? May a namespace label contain a dot? Does a subgraph node see the parent's store? What does the parent see when a subgraph fans out and then interrupts once? Can another process resume through the parent? Which keys reach the parent when the subgraph has input and output schemas?
- **Finding:** yes, the search finds the saved question. The index key for the SQLite store is `text_fields`, not `fields`; `fields` is ignored silently and the whole JSON value gets embedded. Dotted labels are rejected, so model names must be sanitised. `runtime.store` is shared with the subgraph. The parent's `next` is `("answers",)` and it carries the subgraph's interrupt (`aget_state(..., subgraphs=True)` shows the inner state). Resuming through the parent's config works. Only the output schema's keys reach the parent.
- **Used by:** [[Answers (subgraph)]] and [[answers-bank]]. See [[Store]], [[Embedding index]], [[Input and output schemas]], [[Store database]], [[ADR-023-answers-subgraph]], [[Ch09-store-memory]], [[Ch10-subgraphs]].

## subgraph_in_node.py

- **Question:** when a subgraph is called from inside a node (not added as a node): does the run's context reach it without passing `context=` again? Does it save checkpoints in the parent's thread? When a parallel branch pauses and the thread resumes, does the subgraph run again?
- **Finding:** the context reaches it, its checkpoints land in the parent thread under its own namespace, and it is **not** run again on resume. This matters because it calls paid models.
- **Used by:** [[Tailor (subgraph)]]. See [[Subgraphs]], [[State mapping]], [[ADR-026-subgraph-called-from-node]], [[Ch11-workflow-patterns]].

## win_playwright_cdp.py

- **Question:** on Windows, can async Playwright (1) attach over CDP to a Chrome that is already running and (2) launch its own headless Chrome and print a PDF?
- **Finding:** both work on the Proactor event loop, using the installed Chrome (`channel="chrome"`) with nothing downloaded. The spike starts a throwaway headless Chrome on port 9333 with a temporary profile, fills a form and reads it back. Separately, Chrome 136+ ignores `--remote-debugging-port` on the default profile, so the automation Chrome needs its own `--user-data-dir`.
- **Used by:** [[core-browser]] (attach for Naukri and forms) and [[tailor-render]] (PDF). See [[Launch vs attach]], [[lib-chrome-cdp]], [[ADR-005-async-first]], [[ADR-025-pdf-and-artifacts]], [[Ch02-tooling]].

## win_uvicorn_playwright.py

- **Question:** can the web console (FastAPI under uvicorn) drive async Playwright in the same process on Windows? Reload and multi-worker modes have historically switched to the Selector loop.
- **Finding:** yes, when uvicorn runs programmatically without reload: the loop is `ProactorEventLoop`, and a request can launch a browser. The console therefore runs uvicorn with no `--reload` and no workers. The same check through `langgraph dev` gives `_WindowsSelectorEventLoop` (found with the [[Loop probe (graph)]]), so browser nodes cannot run under Studio.
- **Used by:** [[web-app]]. See [[lib-uvicorn]], [[lib-fastapi]], [[ADR-005-async-first]], [[Agent Server and Studio]].

## Kept as a test: test_spike_agent_in_node.py

This M0 question was answered as a pytest file instead of a script: can a `create_agent` agent run inside a checkpointed graph's node without writing its message history (full of page content) into the parent thread? It can with `checkpointer=False`. The default, `None`, inherits the parent's checkpointer. See [[Test suite#test_spike_agent_in_node.py]], [[create_agent]], [[apply-form-agent]].

## Related

- [[Test suite]]
- [[Ch02-tooling]]
- [[Ch04-reliability]]
- [[Ch07-checkpoints-threads]]
- [[lib-langgraph]]
- [[lib-playwright]]
- [[ADR-005-async-first]]
