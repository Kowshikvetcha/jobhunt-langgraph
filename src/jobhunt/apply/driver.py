"""Running application threads: start, decide (resume), continue, inspect, prune.

Every CLI command is a separate process. What connects them is the
checkpointer (state/checkpoints.db): `apply` runs a thread until it pauses and
exits; a later `approve` opens the same thread by its id and resumes it with
Command(resume=...). In between, nothing is in memory anywhere (chapter 08).

Each run:
  1. takes the attempt's lease (no two processes advance one thread at once),
  2. invokes the graph with durability="sync" (a checkpoint is on disk before
     the next step starts, so a crash loses at most the step in progress),
  3. copies what the thread now waits for into the applications row, so
     `jobhunt pending` is one SQL query and never opens a thread,
  4. releases the lease.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.store.sqlite.aio import AsyncSqliteStore
from langgraph.types import Command

from jobhunt.apply.graph import GRAPH_VERSION, build
from jobhunt.core.applications import OPEN_STAGES, TERMINAL_STAGES, Busy, lease_owner
from jobhunt.core.context import AppContext
from jobhunt.core.jobs import utc_now
from jobhunt.core.settings import AppSettings


class NotWaiting(Exception):
    """The attempt is not paused for a decision."""


class Finished(Exception):
    """The attempt has ended; a new attempt gets a new thread."""


@asynccontextmanager
async def open_store(services: Any) -> AsyncIterator[AsyncSqliteStore]:
    """The answer bank: LangGraph's Store on state/store.db, with a vector index.

    LEARN: `index` tells the Store how to embed what you save (the "question"
    field, with the `embeddings` role) so asearch(query=...) can find items by
    meaning. sqlite-vec does the vector search inside SQLite.
    """
    settings: AppSettings = services.settings
    settings.paths.state.mkdir(parents=True, exist_ok=True)
    embeddings = await asyncio.to_thread(services.models.embeddings)
    index = {
        "dims": services.models.config("embeddings").dims,
        "embed": embeddings,
        # The SQLite store reads "text_fields" (the generic IndexConfig says
        # "fields"); an unknown key is ignored silently and the WHOLE value is
        # embedded, answer and all. bank.save() also passes index= explicitly.
        "text_fields": ["question"],
    }
    async with AsyncSqliteStore.from_conn_string(
        str(settings.paths.store_db), index=index
    ) as store:
        await store.setup()
        try:
            yield store
        finally:
            await _stop_batch_task(store)


async def _stop_batch_task(store: Any) -> None:
    """Stop the store's batching task before the store is dropped.

    LEARN: LangGraph's async stores batch their reads and writes in a
    background asyncio task. Nothing awaits it on close: the store's __del__
    only cancels it, and the task is garbage-collected mid-cancel, which
    asyncio reports as "Task was destroyed but it is pending!". Harmless, but
    the console opens a store per page, so it said so in your terminal.
    """
    task = getattr(store, "_task", None)
    if task is not None and not task.done():
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


@asynccontextmanager
async def open_graph(services: Any) -> AsyncIterator[Any]:
    """The application graph compiled with the persistent checkpointer AND store."""
    settings: AppSettings = services.settings
    settings.paths.state.mkdir(parents=True, exist_ok=True)
    async with (
        AsyncSqliteSaver.from_conn_string(str(settings.paths.checkpoints_db)) as saver,
        open_store(services) as store,
    ):
        # LEARN: compile(store=...) makes the store available to every node,
        # subgraphs included, as `runtime.store`.
        yield build().compile(checkpointer=saver, store=store, name="application")


def thread_config(app: dict[str, Any], checkpoint_id: str | None = None) -> dict[str, Any]:
    configurable: dict[str, Any] = {"thread_id": app["thread_id"]}
    if checkpoint_id:
        # Addressing one checkpoint needs its namespace too: "" is the top-level
        # graph (subgraphs have their own). Reading works without it; writing a
        # fork with aupdate_state fails with KeyError('checkpoint_ns').
        configurable["checkpoint_id"] = checkpoint_id
        configurable["checkpoint_ns"] = ""
    # LEARN: "metadata" in the run config is stored on every checkpoint it writes.
    return {
        "configurable": configurable,
        "metadata": {"graph_version": app["graph_version"], "application_id": app["id"]},
    }


async def _sync_row(services: Any, graph: Any, app: dict[str, Any]) -> None:
    """Mirror the thread's position into the applications row."""
    snap = await graph.aget_state(thread_config(app))
    store = services.applications
    if snap.interrupts:
        kind = (snap.interrupts[0].value or {}).get("kind", "unknown")
        await asyncio.to_thread(
            store.update, app["id"], stage="waiting", waiting_kind=kind,
            waiting_since=utc_now(), last_error=None,
        )  # fmt: skip
    elif snap.next:
        await asyncio.to_thread(store.update, app["id"], stage="running", waiting_kind=None)
    else:
        # The graph ended; its record node already wrote stage and outcome.
        await asyncio.to_thread(store.update, app["id"], last_error=None)


async def _run(
    services: Any,
    graph: Any,
    app: dict[str, Any],
    inputs: Any,
    http: Any = None,
    *,
    allow_submit: bool = False,
) -> dict[str, Any]:
    store = services.applications
    owner = lease_owner()
    if not await asyncio.to_thread(store.take_lease, app["id"], owner):
        held = await asyncio.to_thread(store.get, app["id"])
        raise Busy(
            f"application #{app['id']} is being run by {held['lease_owner']} "
            f"(lease until {held['lease_until']}); try again later"
        )
    try:
        try:
            await graph.ainvoke(
                inputs,
                thread_config(app),
                context=AppContext(
                    services=services, mode=app["mode"], http=http, allow_submit=allow_submit
                ),  # fmt: skip
                durability="sync",
            )
        except Exception as exc:
            from pydantic import ValidationError

            if not isinstance(exc, ValidationError):  # an invalid answer changes nothing
                await asyncio.to_thread(
                    store.update, app["id"], last_error=f"{type(exc).__name__}: {exc}"[:500]
                )
            raise
        await _sync_row(services, graph, app)
    finally:
        await asyncio.to_thread(store.release_lease, app["id"], owner)
    return await asyncio.to_thread(store.get, app["id"])


# --------------------------------------------------------------------------
# start / decide / continue
# --------------------------------------------------------------------------
async def start(
    services: Any, graph: Any, job_id: str, mode: str = "dry_run", *, http: Any = None
) -> dict[str, Any]:
    """New attempt -> new thread "job:<id>:<n>"; runs until the first pause or the end."""
    app = await open_attempt(services, job_id, mode)
    return await run_attempt(services, graph, app, http=http)


async def open_attempt(services: Any, job_id: str, mode: str = "dry_run") -> dict[str, Any]:
    """The applications row for a new attempt (raises AlreadyOpen). The console
    creates it first, so it can show the new #id while the thread runs."""
    return await asyncio.to_thread(services.applications.create, job_id, mode, GRAPH_VERSION)


async def run_attempt(services: Any, graph: Any, app: dict[str, Any], *,
                      http: Any = None) -> dict[str, Any]:  # fmt: skip
    """Run a new attempt's thread until its first pause or the end."""
    inputs = {"job_id": app["job_id"], "mode": app["mode"], "application_id": app["id"]}
    return await _run(services, graph, app, inputs, http)


async def waiting_payload(graph: Any, app: dict[str, Any]) -> dict[str, Any]:
    """What the thread is paused on (read from the checkpoint, never from memory)."""
    snap = await graph.aget_state(thread_config(app))
    if not snap.interrupts:
        raise NotWaiting(f"application #{app['id']} is not waiting for a decision")
    return snap.interrupts[0].value


async def decide(
    services: Any,
    graph: Any,
    app_id: int,
    decision: str,
    note: str = "",
    *,
    packet_hash: str | None = None,
    http: Any = None,
    allow_submit: bool = False,
) -> dict[str, Any]:
    """Resume a paused thread with your decision ("approve" or "reject").

    For an approval, `packet_hash` is the hash of the packet you were shown;
    by default the one the thread is waiting with (the CLI shows it first).
    `allow_submit`: this approval may SUBMIT a live application (ADR-030); only
    the CLI's `approve --submit` sets it, after you confirm.
    """
    app = await asyncio.to_thread(services.applications.get, app_id)
    if app["stage"] in TERMINAL_STAGES:
        raise Finished(f"application #{app_id} has ended ({app['outcome']})")
    payload = await waiting_payload(graph, app)
    if payload.get("kind") == "questions":
        if decision != "reject":
            raise NotWaiting(
                f"application #{app_id} is waiting for answers: use `jobhunt answer {app_id}`"
            )
        # Rejecting at the questions pause gives up this application.
        return await _run(
            services, graph, app, Command(resume={"answers": {}, "abandon": True}), http
        )
    value: dict[str, Any] = {"decision": decision, "note": note}
    if payload.get("kind") == "approve":
        value["packet_hash"] = payload["packet_hash"] if packet_hash is None else packet_hash
    if payload.get("kind") == "check_sent":
        raise NotWaiting(f"application #{app_id} asks whether it went through: "
                         f"use `jobhunt sent {app_id} confirmed|not_sent`")  # fmt: skip
    if payload.get("kind") == "handoff":
        raise NotWaiting(f"application #{app_id} waits for you to apply by hand: "
                         f"use `jobhunt done {app_id} applied|skipped`")  # fmt: skip
    # LEARN: Command(resume=value) answers the pending interrupt(); the paused
    # node runs again from its start and interrupt() returns `value`.
    return await _run(services, graph, app, Command(resume=value), http,
                      allow_submit=allow_submit and decision == "approve")  # fmt: skip


async def answer_sent(
    services: Any, graph: Any, app_id: int, sent: str, note: str = ""
) -> dict[str, Any]:
    """Your answer to "did it go through?": "confirmed" or "not_sent"."""
    app = await asyncio.to_thread(services.applications.get, app_id)
    if app["stage"] in TERMINAL_STAGES:
        raise Finished(f"application #{app_id} has ended ({app['outcome']})")
    payload = await waiting_payload(graph, app)
    if payload.get("kind") != "check_sent":
        raise NotWaiting(f"application #{app_id} is waiting for your {payload.get('kind')}")
    return await _run(services, graph, app, Command(resume={"sent": sent, "note": note}))


async def answer_handoff(
    services: Any, graph: Any, app_id: int, done: str, note: str = ""
) -> dict[str, Any]:
    """You applied by hand ("applied") or chose not to ("skipped") (M6c)."""
    app = await asyncio.to_thread(services.applications.get, app_id)
    if app["stage"] in TERMINAL_STAGES:
        raise Finished(f"application #{app_id} has ended ({app['outcome']})")
    payload = await waiting_payload(graph, app)
    if payload.get("kind") != "handoff":
        raise NotWaiting(f"application #{app_id} is waiting for your {payload.get('kind')}")
    return await _run(services, graph, app, Command(resume={"done": done, "note": note}))


async def answer_questions(
    services: Any, graph: Any, app_id: int, answers: dict[str, Any], *, http: Any = None
) -> dict[str, Any]:
    """Resume the answers subgraph's pause with your answers ({question id: answer}).

    The resume goes to the PARENT thread; LangGraph routes it to the pending
    interrupt inside the subgraph (chapter 10)."""
    app = await asyncio.to_thread(services.applications.get, app_id)
    if app["stage"] in TERMINAL_STAGES:
        raise Finished(f"application #{app_id} has ended ({app['outcome']})")
    payload = await waiting_payload(graph, app)
    if payload.get("kind") != "questions":
        raise NotWaiting(f"application #{app_id} is waiting for your {payload.get('kind')}")
    return await _run(services, graph, app, Command(resume={"answers": answers}), http)


async def continue_(
    services: Any, graph: Any, app_id: int, *, http: Any = None, allow_submit: bool = False
) -> dict[str, Any]:
    """Continue a thread that stopped on an error (or a crash) from its last checkpoint.
    `allow_submit`: a live submit that stopped before its click may click now."""
    app = await asyncio.to_thread(services.applications.get, app_id)
    if app["stage"] in TERMINAL_STAGES:
        raise Finished(f"application #{app_id} has ended ({app['outcome']})")
    snap = await graph.aget_state(thread_config(app))
    if snap.interrupts:
        raise NotWaiting(f"application #{app_id} is waiting for your decision, not stuck")
    # LEARN: invoking with None means "no new input: carry on from the last
    # checkpoint". Steps that already finished are not run again.
    return await _run(services, graph, app, None, http, allow_submit=allow_submit)


# --------------------------------------------------------------------------
# queued decisions (M9, ADR-040)
# --------------------------------------------------------------------------
class LiveNeedsYou(Exception):
    """A live approval cannot be applied from a queue: it would end the thread
    without sending (no submit permission), or send without you watching."""


async def apply_request(services: Any, graph: Any, req: dict[str, Any], *,
                        http: Any = None) -> dict[str, Any]:  # fmt: skip
    """Apply one queued decision (made in the console while another process
    held the thread's lease). Never with submit permission."""
    app_id, p = req["application_id"], req["payload"]
    kind = req["kind"]
    if kind == "decide":
        if p["decision"] == "approve":
            app = await asyncio.to_thread(services.applications.get, app_id)
            if app["mode"] == "live":
                raise LiveNeedsYou(f"application #{app_id} is live: approve it yourself "
                                   "(console or `jobhunt approve --submit`)")  # fmt: skip
        return await decide(services, graph, app_id, p["decision"], p.get("note", ""),
                            packet_hash=p.get("packet_hash"), http=http)  # fmt: skip
    if kind == "answer":
        return await answer_questions(services, graph, app_id, p["answers"], http=http)
    if kind == "handoff":
        return await answer_handoff(services, graph, app_id, p["done"], p.get("note", ""))
    if kind == "sent":
        return await answer_sent(services, graph, app_id, p["sent"], p.get("note", ""))
    raise ValueError(f"unknown request kind {kind!r}")


# --------------------------------------------------------------------------
# history (time travel, read-only) and pruning
# --------------------------------------------------------------------------
async def history(graph: Any, app: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    async for snap in graph.aget_state_history(thread_config(app)):
        meta = snap.metadata or {}
        rows.append(
            {
                "checkpoint_id": snap.config["configurable"]["checkpoint_id"],
                "step": meta.get("step"),
                "source": meta.get("source"),
                "next": list(snap.next),
                "waiting": [i.value.get("kind") for i in snap.interrupts],
                "created_at": snap.created_at,
                "graph_version": meta.get("graph_version"),
            }
        )
    return rows


async def state_at(graph: Any, app: dict[str, Any], checkpoint_id: str) -> dict[str, Any]:
    """The thread's state as it was at one checkpoint. Read-only: application
    threads are never replayed from the CLI (a replay re-runs nodes, and in M6b
    one of them submits)."""
    snap = await graph.aget_state(thread_config(app, checkpoint_id))
    return snap.values


async def prune(services: Any, graph: Any, days: int) -> list[int]:
    """Delete the checkpoints of attempts that ended more than `days` ago.
    The applications rows stay: the domain record is the history you keep."""
    cutoff = (dt.datetime.now(dt.UTC) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    pruned = []
    for app in await asyncio.to_thread(services.applications.finished_before, cutoff):
        await graph.checkpointer.adelete_thread(app["thread_id"])
        pruned.append(app["id"])
    return pruned


__all__ = [
    "OPEN_STAGES",
    "Busy",
    "Finished",
    "NotWaiting",
    "answer_questions",
    "continue_",
    "decide",
    "history",
    "open_graph",
    "prune",
    "start",
    "state_at",
    "waiting_payload",
]
