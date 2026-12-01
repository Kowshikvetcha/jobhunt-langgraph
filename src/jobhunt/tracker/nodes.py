"""Nodes of the tracker graph (wiring: graph.py).

    fetch_mail -> screen --Send x N batches--> classify --> match -> finish
                    '------(nothing to sort)----------------^

* fetch_mail  new message ids since the last run; their sender, subject and
              snippet (bodies are not downloaded here)
* screen      rules: ignore what is not about an application (no LLM)
* classify    ONE batch of mail per task: bodies read, masked, sorted by one
              LLM call, every answer checked; problems asked again alone
* match       code ties each sorted mail to your application; the job's stage moves on
* finish      the run's summary, and where the next run starts

Every Gmail call is synchronous (Google's client) and runs in a worker thread.
"""

from __future__ import annotations

import asyncio
import functools
import time
import uuid
from collections import Counter
from typing import Any, Literal

from langgraph.errors import NodeError
from langgraph.runtime import Runtime
from langgraph.types import Command, Send

from jobhunt.core.budget import BudgetExceeded
from jobhunt.core.context import AppContext, get_services
from jobhunt.core.gmail import GmailUnavailable
from jobhunt.core.pii import Masker, literal_patterns, load_private_values
from jobhunt.tracker import prompts, rules
from jobhunt.tracker.state import ClassifyTask, TrackerState

DAY = 24 * 3600
OVERLAP_S = 60  # re-read the last minute: Gmail's "after:" has 1 s steps
GMAIL_PARALLEL = 4  # Gmail reads at the same time (one client per worker thread)


def new_run_id() -> str:
    return "m" + time.strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]


def _need(services: Any) -> tuple[Any, Any]:
    if services.gmail is None:
        raise GmailUnavailable("no Gmail token: set [gmail] token_path in data/preferences.toml")
    if services.mail is None:
        raise RuntimeError("no mail store")
    return services.gmail, services.mail


async def _gather_threads(fn: Any, items: list[Any]) -> list[Any]:
    """fn(item) for every item in worker threads, a few at a time, in order."""
    gate = asyncio.Semaphore(GMAIL_PARALLEL)

    async def one(item: Any) -> Any:
        async with gate:
            return await asyncio.to_thread(fn, item)

    return list(await asyncio.gather(*(one(i) for i in items)))


# --------------------------------------------------------------------------
# fetch_mail: what arrived since the last run
# --------------------------------------------------------------------------
async def fetch_mail(state: TrackerState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    gmail, store = _need(services)
    cfg = services.settings.tracker
    run_id, now = new_run_id(), time.time()
    cursor = await asyncio.to_thread(store.cursor)
    if state.get("days"):
        since = now - state["days"] * DAY
    elif cursor:
        since = cursor - OVERLAP_S
    else:
        since = now - cfg.lookback_days * DAY
    limit = state.get("limit") or cfg.max_messages
    await asyncio.to_thread(store.start_run, run_id, int(since))
    # Gmail lists newest first; read the OLDEST first, so a capped run is
    # continued by the next one (from the newest mail it read).
    ids = list(reversed(await asyncio.to_thread(gmail.list_since, since, min(limit * 5, 2000))))
    known = await asyncio.to_thread(store.known, ids)
    new = [i for i in ids if i not in known][:limit]
    metas = await _gather_threads(gmail.meta, new)
    await asyncio.to_thread(store.add, metas, run_id)
    until = max((m["received_epoch"] for m in metas), default=None)
    runtime.stream_writer({"step": "fetched", "new": len(metas), "listed": len(ids)})
    return {"run_id": run_id, "since_epoch": int(since), "until_epoch": until or cursor,
            "fetched": len(metas)}  # fmt: skip


# --------------------------------------------------------------------------
# screen: rules decide what is about an application (no LLM)
# --------------------------------------------------------------------------
async def screen(state: TrackerState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    _gmail, store = _need(services)
    cfg = services.settings.tracker
    cands = await asyncio.to_thread(store.candidates)
    companies = sorted({c["company"] for c in cands if c["company"]})
    ignored = 0
    for row in await asyncio.to_thread(store.with_status, "new"):
        keep, why = rules.screen(row, companies, cfg)
        ignored += not keep
        await asyncio.to_thread(store.set_status, row["id"], "pending" if keep else "ignored", why)
    llm_on = state.get("llm", cfg.llm)
    # Pending mail of earlier runs too (the LLM was off, or the budget ran out).
    pending = [r["id"] for r in await asyncio.to_thread(store.with_status, "pending")]
    size = cfg.batch_size
    chunks = [pending[i : i + size] for i in range(0, len(pending), size)] if llm_on else []
    runtime.stream_writer({"step": "screened", "ignored": ignored, "to_sort": len(pending)})
    return {"ignored": ignored, "chunks": chunks, "llm": llm_on}


# LEARN: the fan-out is over BATCHES, not mails. One LLM call per batch of
# `batch_size` mails (cheaper than one call each), several batches in
# parallel (max_concurrency, set by the CLI). Chapter 15 compares the options.
def route_classify(state: TrackerState) -> list[Send] | Literal["match"]:
    chunks = state.get("chunks") or []
    if not chunks:
        return "match"
    return [Send("classify", ClassifyTask(ids=c, run_id=state["run_id"])) for c in chunks]


# --------------------------------------------------------------------------
# classify: ONE batch -> one LLM call, every answer checked
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=2)
def _patterns(path: str, _mtime: float) -> list:
    from pathlib import Path

    return literal_patterns(load_private_values(Path(path)))


def masker_for(settings: Any) -> Masker:
    p = settings.paths.private_values
    return Masker(_patterns(str(p), p.stat().st_mtime if p.exists() else 0.0))


async def classify(task: ClassifyTask, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    gmail, store = _need(services)
    cfg = services.settings.tracker
    rows = [await asyncio.to_thread(store.get, i) for i in task["ids"]]
    bodies = await _gather_threads(gmail.body, task["ids"])
    masker = masker_for(services.settings)
    # Short local ids ("e1") for the model; the masker is shared by the batch,
    # so a quote it returns can be unmasked for your record.
    ids = {f"e{n}": r["id"] for n, r in enumerate(rows, 1)}
    texts = {eid: prompts.excerpt(r["sender"], r["subject"], body, masker, cfg.excerpt_chars)
             for eid, r, body in zip(ids, rows, bodies, strict=True)}  # fmt: skip
    kept, problems, budget_hit = await sort_texts(services, cfg.role, texts)
    out = []
    for eid, mid in ids.items():
        if eid in kept:
            f = kept[eid]
            facts = (masker.unmask(f.company), masker.unmask(f.role), masker.unmask(f.evidence))
            await asyncio.to_thread(store.classified, mid, f.category, facts[0], facts[1],
                                    facts[2][:300])  # fmt: skip
            out.append({"id": mid, "status": "classified", "category": f.category})
        elif eid in problems:
            await asyncio.to_thread(store.set_status, mid, "unclassified", problems[eid])
            out.append({"id": mid, "status": "unclassified", "why": problems[eid]})
        else:  # the budget ran out first: stays pending for the next run
            out.append({"id": mid, "status": "pending", "why": "LLM budget reached for today"})
    runtime.stream_writer({"step": "sorted", "n": len(out), "budget": budget_hit})
    return {"sorted": out}


async def sort_texts(services: Any, role: str, texts: dict[str, str]
                     ) -> tuple[dict[str, prompts.MailFacts], dict[str, str], bool]:  # fmt: skip
    """One batch of excerpts ({short id: text}) sorted by one call, every answer
    checked, failures asked again alone. (kept, final problems, budget ran out).
    Also the target of `jobhunt eval mail` (M10)."""
    kept: dict[str, prompts.MailFacts] = {}
    problems: dict[str, str] = {}  # final: checked, asked again, still wrong
    try:
        model = (await services.models.achat(role)).with_structured_output(prompts.MailBatch)
        async with services.budget.atrack(role):
            batch = await model.ainvoke(prompts.messages(list(texts.items())))
        kept, first = prompts.check(batch, texts)
        if len(texts) == 1:
            problems = first
        # LEARN: a batch answer that fails its check is asked again ALONE,
        # once: no neighbour to confuse it with. Still wrong -> not used.
        for eid in first if len(texts) > 1 else []:
            async with services.budget.atrack(role):
                one = await model.ainvoke(prompts.messages([(eid, texts[eid])]))
            k, p = prompts.check(one, {eid: texts[eid]})
            kept.update(k)
            problems.update(p)
    except BudgetExceeded:
        return kept, problems, True
    return kept, problems, False


async def classify_failed(task: ClassifyTask, error: NodeError) -> Command:
    """A batch that failed for good (Gmail or the model): its mail stays
    pending, and the run goes on to match what was sorted."""
    why = f"{type(error.error).__name__}: {error.error}"[:200]
    return Command(update={"sorted": [{"id": i, "status": "pending", "why": why}
                                      for i in task["ids"]]}, goto="match")  # fmt: skip


# --------------------------------------------------------------------------
# match: code ties mail to applications; the job's stage moves on
# --------------------------------------------------------------------------
async def match(state: TrackerState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    _gmail, store = _need(services)
    cands = await asyncio.to_thread(store.candidates)
    skip = services.settings.tracker.ats_domains
    out = []
    for row in await asyncio.to_thread(store.to_match):
        hit, how = rules.match(row, cands, skip)
        if hit is None:
            await asyncio.to_thread(store.unmatched, row["id"], how)
            out.append({"id": row["id"], "job_id": None, "why": how})
            continue
        await asyncio.to_thread(store.matched, row["id"], hit["job_id"], hit["application_id"], how)
        stage = rules.STAGE.get(row["category"])
        moved = bool(stage) and await asyncio.to_thread(
            store.advance, hit["job_id"], stage, row["received_at"], row["id"]
        )
        out.append({"id": row["id"], "job_id": hit["job_id"], "how": how,
                    "stage": stage if moved else None})  # fmt: skip
    return {"matched": out}


# --------------------------------------------------------------------------
# finish
# --------------------------------------------------------------------------
async def finish(state: TrackerState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    _gmail, store = _need(services)
    sorted_ = state.get("sorted", [])
    matched = state.get("matched", [])
    summary = {
        "fetched": state.get("fetched", 0),
        "ignored": state.get("ignored", 0),
        "sorted": dict(Counter(r["category"] for r in sorted_ if r["status"] == "classified")),
        "unclassified": sum(r["status"] == "unclassified" for r in sorted_),
        "still_pending": len(await asyncio.to_thread(store.with_status, "pending")),
        "llm": state.get("llm", True),
        "matched": sum(1 for m in matched if m["job_id"]),
        "unmatched": [m["id"] for m in matched if not m["job_id"]],
        "moved": [{"job_id": m["job_id"], "stage": m["stage"]} for m in matched if m.get("stage")],
    }
    await asyncio.to_thread(store.finish_run, state["run_id"], state.get("until_epoch"), summary)
    return {"summary": summary}
