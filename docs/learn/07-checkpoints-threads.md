# 07 — Checkpointers, threads, durability and time travel

## The problem

Discover and triage run start to finish in under a minute. An application does
not: it needs *you*, and you might answer the next morning. Between those
moments the program exits, the laptop sleeps, Windows updates. The graph has to
**stop, be saved, and continue later** in exactly the place it stopped — from a
different process.

That is what a **checkpointer** gives a LangGraph graph.

Official docs: [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence),
[Durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution),
[Time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel).

## The concepts

### 1. A checkpointer saves the state after every super-step

```python
async with AsyncSqliteSaver.from_conn_string("state/checkpoints.db") as saver:
    graph = build().compile(checkpointer=saver)
```

After each super-step LangGraph writes a **checkpoint**: every state key's value,
which nodes run next, and any pending interrupt. Our application graph produces
about 8 per thread. `graph.aget_state(config)` reads the latest as a
`StateSnapshot` (`values`, `next`, `interrupts`, `metadata`, `config`,
`created_at`, `parent_config`).

We use `AsyncSqliteSaver` (package `langgraph-checkpoint-sqlite`) on
`state/checkpoints.db`: async (ADR-005), a file, no server (ADR-009).
`InMemorySaver` is the same idea for tests that do not need a file.

### 2. A thread is one saved history

```python
config = {"configurable": {"thread_id": "job:greenhouse:acme:123:1"}}
```

Every checkpoint belongs to a `thread_id`. **One application attempt = one
thread**, named `job:<job id>:<attempt>` ([ADR-018](../decisions/ADR-018-thread-per-attempt.md)):

- A finished thread is never run again; trying again is a new attempt with a
  new thread (`…:2`). The history of the first attempt stays intact.
- Threads are **top-level** graphs, not subgraphs of a big "daily run" graph:
  an interrupt inside a subgraph pauses the whole parent, so one job waiting
  for you would block every other job.
- The `applications` table holds one row per thread, so "what is waiting for
  me?" is one SQL query that never opens a thread (ADR-019).

### 3. Durability: when exactly is the checkpoint on disk?

`ainvoke(..., durability=...)` chooses:

| Mode | Writes the checkpoint | Use it for |
|---|---|---|
| `"exit"` | only when the run ends or pauses | short runs you can just restart (discover, triage — they have no checkpointer at all) |
| `"async"` | in the background while the next step runs | the default: fast, a crash may lose the last step |
| `"sync"` | before the next step starts | **application threads**: a step that ran is a step that is saved |

The driver always uses `"sync"`. When M6b adds a submit step, "did we already
click submit?" must never depend on a checkpoint that was still being written.

### 4. Crash recovery: invoke with `None`

If a node raises (or the process dies), the thread stays at its last saved
checkpoint. `graph.ainvoke(None, config)` means *no new input — carry on*:
LangGraph re-runs only the steps that had not finished.
`jobhunt continue <#>` does exactly that; the test
`test_crash_then_continue_from_the_last_checkpoint` crashes `prepare` and shows
that `tailor` (already saved) does not run again.

### 5. Metadata on every checkpoint

```python
{"configurable": {"thread_id": ...}, "metadata": {"graph_version": "application-v1"}}
```

Anything in the run config's `metadata` is stored on each checkpoint it
writes. Threads can wait for days while the code changes between milestones;
`graph_version` says which graph a paused thread was started with.

### 6. Time travel: history, replay, fork

```python
async for snap in graph.aget_state_history(config):   # newest first
    snap.config["configurable"]["checkpoint_id"], snap.next, snap.interrupts
```

- **Inspect**: `aget_state` with a `checkpoint_id` gives the state as it was
  then. `jobhunt history <#>` lists the checkpoints; `--at <id>` shows one.
- **Replay**: invoking from an old checkpoint re-runs the steps after it.
  Careful: answers you already gave are **replayed too** — resuming the old
  "waiting for approval" checkpoint with *reject* still produced *approve*
  (see the spike).
- **Fork**: `aupdate_state(old_config, values)` writes a NEW checkpoint
  branching from the old one; resuming that branch takes a new answer.

For application threads the CLI only **reads** history. A replay or fork
re-runs nodes after the checkpoint, and the test shows a fork re-running
`record`, which rewrote the domain row. In M6b one of those nodes submits.

### 7. Pruning

Checkpoints are execution state, not your record. `jobhunt prune-threads
--days 30` deletes the checkpoints of attempts that ended a month ago
(`checkpointer.adelete_thread`); the `applications` rows — what you decided and
why — stay.

## In this repo

| File | What to look at |
|---|---|
| [apply/driver.py](../../src/jobhunt/apply/driver.py) | `open_graph` (checkpointer), `thread_config`, `_run` (durability, lease, row sync), `continue_`, `history`, `prune` |
| [apply/graph.py](../../src/jobhunt/apply/graph.py) | the graph; `GRAPH_VERSION`; the `tailor`+`answers` join |
| [core/applications.py](../../src/jobhunt/core/applications.py) | one row per thread; leases |
| [scripts/spikes/interrupt_resume.py](../../scripts/spikes/interrupt_resume.py) | checkpoints, cross-process resume, replay vs fork — verified |
| [tests/test_application.py](../../tests/test_application.py) | crash + continue, history, fork, prune |

## Gotchas we hit

- **Replaying a checkpoint replays the human's answer.** The pending resume
  value is saved with the checkpoint. To answer differently you must fork
  (`aupdate_state`) first.
- **Addressing one checkpoint needs `checkpoint_ns`.** Reading with
  `{"thread_id", "checkpoint_id"}` works; *writing* a fork from it fails with
  `KeyError('checkpoint_ns')`. Use `""` (the top-level graph) or reuse
  `snapshot.config`.
- **A fork re-runs side effects.** Obvious once seen in a test; a good reason
  to keep side effects in their own idempotent nodes and history read-only.
- **The graph needs a checkpointer only where it pauses.** Discover and triage
  are compiled without one (they restart cheaply, and their LLM answers are
  cached); Studio adds its own when it serves a graph.

## Try it

```powershell
uv run jobhunt apply --top 2        # two threads, each pauses for approval
uv run jobhunt threads              # their rows
uv run jobhunt history 1            # checkpoints of #1, newest first
uv run jobhunt history 1 --at <checkpoint id>
uv run python scripts/spikes/interrupt_resume.py
uv run pytest tests/test_application.py -v
```

Experiments:
1. Change `durability="sync"` to `"exit"` in `apply/driver.py`, run
   `test_crash_then_continue_from_the_last_checkpoint`. What can no longer be
   recovered?
2. In a Python shell, open the graph with `open_graph` and print
   `(await graph.aget_state(config)).next` for a waiting thread.
