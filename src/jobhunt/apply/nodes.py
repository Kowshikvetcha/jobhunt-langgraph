"""Nodes and routing of the application graph (wiring: graph.py).

    load_job --(qualified)--> tailor ──────────────┐
        └──(anything else)--> review ─┤ (approve)                                   ┌─> submit ─┐
                                      ├─> read_form -> answers ─┴─> fill_form -> prepare -> approve ─┤        ├─> record
                                      │                                                 └─> handoff ─────────────┤
                                      └─(reject) ───────────────────────────────────────────────────(reject)┴────┘

Rules that keep a paused thread safe (chapter 08):
* An interrupt node only builds a payload and reads the answer. Everything
  before interrupt() runs again on every resume, so nothing there may have a
  side effect.
* Side effects (writing the applications row; the browser in read_form and
  fill_form; submitting) live in their own nodes, and are safe to repeat.
"""  # noqa: E501

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from langgraph.runtime import Runtime
from langgraph.types import interrupt

from jobhunt.answers.facts import load_facts
from jobhunt.apply import channels, form_agent
from jobhunt.apply.channels import portal
from jobhunt.apply.form import form_plan, packet_form
from jobhunt.apply.state import ApplicationState, Decision, HandoffAnswer
from jobhunt.core.attempts import AttemptBlocked
from jobhunt.core.browser import snapshot
from jobhunt.core.budget import BudgetExceeded
from jobhunt.core.context import AppContext, get_services
from jobhunt.core.jobs import utc_now
from jobhunt.discover.sources import naukri as naukri_site
from jobhunt.tailor.graph import graph as tailor_graph
from jobhunt.tailor.resume import relpath, safe_name

# ATS whose application forms the project fills: Greenhouse (M6a), the
# generic portal filler (M6c) and Naukri's Apply button (M7). Anything else is
# handed to you.
SUPPORTED_CHANNELS = {"greenhouse", "naukri", *portal.PORTAL_ATS}

# What the approval says about a Naukri job: its questions come after Apply.
NAUKRI_NOTE = ("Naukri shows its questions only after Apply. Approving clicks Apply; each "
               "question is then answered only from your approved answers, rules over "
               "data/facts.toml or your saved answers. Any other question closes the "
               "drawer before its Save (nothing is sent) and comes back to you.")  # fmt: skip


def packet_hash(packet: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(packet, sort_keys=True).encode()).hexdigest()[:16]


# --------------------------------------------------------------------------
# load_job: what are we applying to, and what did triage say?
# --------------------------------------------------------------------------
async def load_job(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    jobs = await asyncio.to_thread(services.triage.jobs_with_text, [state["job_id"]])
    if not jobs:
        raise KeyError(f"no job {state['job_id']}")
    job = jobs[0]
    t = await asyncio.to_thread(services.triage.get, state["job_id"]) or {}
    meta = await asyncio.to_thread(_job_ats, services, state["job_id"])
    fit = t.get("fit") or {}
    gaps = [r["text"] for r in fit.get("requirements", []) if r["met"] == "no"][:5]
    return {
        "job": {
            "title": job["title"],
            "company": job["company"],
            "location": job["location"],
            "url": job["url"],
            **meta,
        },
        "triage": {
            "verdict": t.get("verdict", "untriaged"),
            "reason_code": t.get("reason_code", ""),
            "reasons": t.get("reasons") or [],
            "fit_score": t.get("fit_score"),
            "summary": fit.get("summary", ""),
            "gaps": gaps,
            "judge": (t.get("judge") or {}).get("reason", ""),
        },
        "channel": meta["ats"] if meta["ats"] in SUPPORTED_CHANNELS else "handoff",
        "events": [f"{utc_now()} loaded job ({t.get('verdict', 'untriaged')})"],
    }


def _job_ats(services: Any, job_id: str) -> dict[str, Any]:
    row = services.jobs.conn.execute(
        "SELECT source, ats, board_token, ats_job_id FROM jobs WHERE id = ?", (job_id,)
    ).fetchone()
    return {
        "source": row["source"],
        "ats": row["ats"],
        "board_token": row["board_token"],
        "ats_job_id": row["ats_job_id"],
    }


def route_after_load(state: ApplicationState) -> list[str] | Literal["review"]:
    # LEARN: returning a LIST of node names starts both in the same super-step
    # (a static fan-out; compare Send in M1, which fans out over data).
    if state["triage"]["verdict"] == "qualified":
        return ["tailor", "read_form"]
    return "review"


# --------------------------------------------------------------------------
# review: PAUSE for a job triage did not qualify (needs_me, skipped, untriaged)
# --------------------------------------------------------------------------
def review(state: ApplicationState) -> dict:
    payload = {
        "kind": "review",
        "question": "Triage did not qualify this job. Continue with the application?",
        "job": state["job"],
        "triage": state["triage"],
    }
    # LEARN: the first call raises GraphInterrupt: the thread is saved and
    # ainvoke() returns. On resume this node runs AGAIN from the top, and this
    # same call returns your (validated) answer instead of pausing.
    answer: Decision = interrupt(payload, response_schema=Decision)
    return {
        "review": answer.model_dump(),
        "events": [f"{utc_now()} review: {answer.decision}"],
    }


def route_after_review(state: ApplicationState) -> list[str] | Literal["record"]:
    if state["review"]["decision"] == "approve":
        return ["tailor", "read_form"]
    return "record"


# --------------------------------------------------------------------------
# read_form: which questions does the form ask? (other ATS: read from the page)
# --------------------------------------------------------------------------
READING_KEYS = ("status", "url", "final_url", "reveal", "frame", "reason", "source", "agent",
                "snapshot")  # fmt: skip


async def read_form(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    # LEARN: runs in parallel with tailor and BEFORE the answers subgraph (the
    # edge read_form -> answers): for these forms the page itself is the list
    # of questions. It opens the page and never types, so it is safe to repeat.
    channel, job = state["channel"], state["job"]
    if channel == "naukri":
        return await _read_naukri(state, runtime)
    if channel not in portal.PORTAL_ATS:
        # Greenhouse: its API lists the questions. Handoff: there is no filler.
        return {"events": [f"{utc_now()} read_form: not needed ({channel})"]}
    url = portal.form_url(job)
    if portal.needs_handoff(url):
        reading = {"status": "handoff", "url": url, "reason": "this site needs an account"}
        return {"reading": reading, "channel": "handoff",
                "events": [f"{utc_now()} read_form: handoff ({reading['reason']})"]}  # fmt: skip
    # Only the posting's own site and the ATS's domains, ever (ADR-032).
    allowed = tuple(dict.fromkeys(portal.allowed_hosts(job.get("url") or url, job.get("ats") or "")
                                  + (portal.site_of(url),)))  # fmt: skip
    services = await get_services(runtime)
    if services.browser is None:
        reading = {"status": "unavailable", "url": url, "reason": "no browser configured"}
        return {"reading": reading, "events": [f"{utc_now()} read_form: unavailable"]}
    settings = services.settings
    snaps = settings.paths.artifacts / "snapshots"
    async with services.browser.page() as page:
        try:
            reading = await portal.read_form(page, url, allowed)
            reading["source"] = "page"
            if reading["status"] == "incomplete":
                reading = await _read_with_agent(page, reading, services, allowed)
        except Exception as exc:
            # A browser or model error stops the run (`jobhunt continue` retries);
            # the page is kept for diagnosis first.
            await snapshot(page, snaps, state["job_id"], "read_error", note=str(exc)[:300],
                           keep_days=settings.browser.snapshot_keep_days)  # fmt: skip
            raise
        if reading["status"] != "read":
            shot = await snapshot(page, snaps, state["job_id"], f"read_{reading['status']}",
                                  note=reading.get("reason", ""),
                                  keep_days=settings.browser.snapshot_keep_days)  # fmt: skip
            reading["snapshot"] = {k: relpath(Path(v), settings.paths.root)
                                   for k, v in shot.items()}  # fmt: skip
    fields = portal.public_fields(reading.get("fields") or [])
    stored = {k: reading[k] for k in READING_KEYS if reading.get(k) is not None}
    stored.update(allowed=list(allowed), fields=fields, questions=portal.questions_from(fields))
    by = " by the form agent" if reading.get("source") == "form agent" else ""
    detail = reading.get("reason") or f"{len(stored['questions'])} question(s)"
    update: dict[str, Any] = {
        "reading": stored,
        "events": [f"{utc_now()} read_form: {reading['status']}{by} ({detail})"],
    }
    if reading["status"] in ("handoff", "refused"):
        update["channel"] = "handoff"  # you apply by hand; the reason goes with it
    return update


NAUKRI_HANDOFF = {
    "company_site": "Naukri sends this job to the company's own site ('Apply on company "
    "site'); its link appears only after a click, which is not made before your approval. "
    "Apply there by hand",
    "applied": "Naukri already shows this job as applied (by you, or before this project)",
    "unknown": "the Naukri job page shows no Apply button",
}


async def _read_naukri(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    """Naukri (M7): open the job page in your automation Chrome and see what it
    offers. Nothing is clicked; the questions come only after Apply."""
    job, services = state["job"], await get_services(runtime)
    settings = services.settings
    url = job.get("url") or ""
    job_id = job.get("ats_job_id") or naukri_site.job_id_from_url(url)
    prior = state.get("reading") or {}
    if not settings.naukri.enabled:
        reading = {"status": "handoff", "url": url, "source": "naukri",
                   "reason": "Naukri is switched off ([naukri] enabled = false)"}  # fmt: skip
    elif services.browser is None:
        reading = {"status": "unavailable", "url": url, "reason": "no browser configured"}
    else:
        stamp = utc_now().replace(":", "").replace("-", "")[:15]
        shot = settings.paths.artifacts / "forms" / safe_name(state["job_id"]) / stamp / "job.png"
        snaps = settings.paths.artifacts / "snapshots"
        async with services.browser.page(attach=True) as page:
            try:
                st, _ = await naukri_site.open_posting(page, url, job_id)
                await asyncio.to_thread(shot.parent.mkdir, parents=True, exist_ok=True)
                await page.screenshot(path=str(shot), timeout=10_000)
            except Exception as exc:
                await snapshot(page, snaps, state["job_id"], "read_error", note=str(exc)[:300],
                               keep_days=settings.browser.snapshot_keep_days)  # fmt: skip
                raise
        if st["problem"]:
            # A login page or a bot check: stop the run; `jobhunt continue` once
            # you have dealt with it in the automation Chrome.
            raise RuntimeError(st["problem"])
        reading = {"url": url, "source": "naukri",
                   "screenshot": relpath(shot, settings.paths.root)}  # fmt: skip
        if st["state"] == "apply":
            # Questions met in an earlier try of THIS thread stay (M7 loop).
            reading.update(status="read", questions=list(prior.get("questions") or []))
        elif st["state"] == "closed":
            reading.update(status="closed", reason="the posting is no longer on Naukri")
        else:
            reading.update(status="handoff", reason=NAUKRI_HANDOFF[st["state"]])
    detail = reading.get("reason") or "Apply button ready"
    update: dict[str, Any] = {"reading": reading,
                              "events": [f"{utc_now()} read_form: naukri {reading['status']} "
                                         f"({detail})"]}  # fmt: skip
    if reading["status"] == "handoff":
        update["channel"] = "handoff"
    return update


async def _read_with_agent(page: Any, reading: dict, services: Any,
                           allowed: tuple[str, ...]) -> dict:  # fmt: skip
    """The deterministic reading was incomplete: let the form agent read the page."""
    cfg = services.settings.form_agent
    if not cfg.enabled:
        return {**reading, "status": "handoff",
                "reason": f"{reading['reason']} (the form agent is off)"}  # fmt: skip
    try:
        async with services.budget.atrack(cfg.role):
            model = await services.models.achat(cfg.role)
            return await form_agent.read(page, reading, model, allowed,
                                         max_model_calls=cfg.max_model_calls,
                                         max_tool_calls=cfg.max_tool_calls)  # fmt: skip
    except BudgetExceeded:
        why = f"{reading['reason']} (LLM budget reached: the form agent did not run)"
        return {**reading, "status": "handoff", "reason": why}


# --------------------------------------------------------------------------
# tailor: calls the tailor SUBGRAPH; runs in parallel with the answers subgraph
# --------------------------------------------------------------------------
async def tailor(state: ApplicationState) -> dict:
    # LEARN: a subgraph CALLED from a node, with explicit STATE MAPPING. The
    # tailor graph has its own schema (drafts, findings, a round counter) and
    # shares no keys with this one, so this node translates both ways:
    #   parent -> child: job_id, job
    #   child -> parent: tailored (+ an `events` line the child knows nothing of)
    # The run's context (services) and checkpointer reach the child on their
    # own; its steps are saved in this thread under "tailor:<task id>" (chapter 11).
    out = await tailor_graph.ainvoke({"job_id": state["job_id"], "job": state["job"]})
    t = out["tailored"]
    detail = t.get("reason") or f"{t.get('rounds', 0)} round(s), {t.get('file', '')}"
    return {"tailored": t, "events": [f"{utc_now()} tailor: {t['status']} ({detail})"]}


# The "answers" node is the answers SUBGRAPH (jobhunt/answers/graph.py), added
# in graph.py. It reads job_id, job, channel and reading from this state and
# writes back only `answers`.


# --------------------------------------------------------------------------
# fill_form: fill the real form in a browser and read it back (dry run: no submit)
# --------------------------------------------------------------------------
def _form_skip(status: str, reason: str) -> dict:
    return {"form": {"status": status, "reason": reason},
            "events": [f"{utc_now()} form: {status} ({reason})"]}  # fmt: skip


async def fill_form(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    # LEARN: a node with a side effect in the OUTSIDE world. It runs after the
    # join (both branches done) and before prepare, never inside the approve
    # pause: code before interrupt() re-runs on every resume. Filling without
    # submitting is safe to repeat, so a crash here is fixed by `continue`.
    answers = state.get("answers") or {}
    if answers.get("status") == "abandoned":
        return _form_skip("skipped", "you gave up at the questions")
    channel, reading = state["channel"], state.get("reading") or {}
    if channel == "handoff":
        why = reading.get("reason") or "no form filler for this site"
        return _form_skip("handoff", f"you apply by hand: {why}")
    if channel != "greenhouse" and reading.get("status") != "read":
        return _form_skip(reading.get("status") or "unavailable",
                          reading.get("reason") or "the form was not read")  # fmt: skip
    if channel == "naukri":
        # LEARN: nothing to fill before your approval: the questions come after
        # Apply, and the Apply click may itself be the application (ADR-036).
        form = {"status": "ready", "url": state["job"].get("url"), "read_by": "Naukri",
                "reason": NAUKRI_NOTE, "screenshot": reading.get("screenshot")}  # fmt: skip
        line = f"{utc_now()} form: ready (Naukri: questions after Apply)"
        return {"form": form, "events": [line]}
    tailored = state.get("tailored") or {}
    if not tailored.get("pdf"):
        why = tailored.get("pdf_error") or tailored.get("reason") or tailored.get("status")
        return _form_skip("blocked", f"no résumé PDF to upload ({why})")
    job = state["job"]
    if channel == "greenhouse" and not (job.get("board_token") and job.get("ats_job_id")):
        return _form_skip("blocked", "the posting has no Greenhouse board/job id")

    services = await get_services(runtime)
    settings = services.settings
    if services.browser is None:
        return _form_skip("unavailable", "no browser configured")
    root = settings.paths.root
    facts = await asyncio.to_thread(load_facts, settings.paths.facts)
    plan = form_plan(answers, root / tailored["file"])
    ch, url, options = channels.target(state, facts)
    stamp = utc_now().replace(":", "").replace("-", "")[:15]
    folder = settings.paths.artifacts / "forms" / safe_name(state["job_id"]) / stamp
    snaps = settings.paths.artifacts / "snapshots"
    keep = settings.browser.snapshot_keep_days
    # BrowserBusy / BrowserUnavailable are NOT caught: the run stops with the
    # reason on the applications row, and `jobhunt continue` tries again.
    async with services.browser.page() as page:
        try:
            report = await ch.fill_form(page, url, plan, screenshot=folder / "form.png",
                                        **options)  # fmt: skip
        except Exception as exc:
            first = (str(exc).strip().splitlines() or [type(exc).__name__])[0][:200]
            report = {"status": "error", "url": url, "reason": first}
        if report["status"] != "filled":
            shot = await snapshot(
                page,
                snaps,
                state["job_id"],
                f"form_{report['status']}",
                note="; ".join(report.get("problems", [])),
                keep_days=keep,
            )
            report["snapshot"] = {k: relpath(Path(v), root) for k, v in shot.items()}
    if report.get("screenshot"):
        report["screenshot"] = relpath(Path(report["screenshot"]), root)
    report["read_by"] = ("Greenhouse's API" if channel == "greenhouse" else
                         "the form agent" if reading.get("source") == "form agent"
                         else "the page")  # fmt: skip
    n_ok = sum(1 for f in report.get("fields", []) if f["ok"])
    detail = report.get("reason") or f"{n_ok}/{len(report.get('fields', []))} fields read back"
    return {"form": report, "events": [f"{utc_now()} form: {report['status']} ({detail})"]}


# --------------------------------------------------------------------------
# prepare: the packet you approve: résumé, answers, and the form as read back
# --------------------------------------------------------------------------
def _packet_answers(answers: dict[str, Any]) -> dict[str, Any]:
    """What the approval shows (and what its hash covers): each answer and where it came from."""
    return {
        "status": answers.get("status"),
        "source": answers.get("source", ""),
        "items": [
            {"label": i["label"], "answer": i["answer"], "source": i["source"],
             "status": i["status"]}
            for i in answers.get("items", [])
        ],
    }  # fmt: skip


async def prepare(state: ApplicationState) -> dict:
    packet = {
        "job": {k: state["job"].get(k) for k in ("title", "company", "location", "url")},
        "triage": {k: state["triage"][k] for k in ("verdict", "fit_score", "summary", "gaps")},
        "channel": state["channel"],
        "resume": state["tailored"],
        "answers": _packet_answers(state["answers"]),
        "form": packet_form(state.get("form") or {"status": "not_filled"}),
        "mode": state["mode"],
    }
    return {
        "packet": packet,
        "packet_hash": packet_hash(packet),
        "events": [f"{utc_now()} prepared packet {packet_hash(packet)}"],
    }


def route_after_prepare(state: ApplicationState) -> Literal["approve", "handoff", "record"]:
    # You chose to give up at the questions pause: nothing left to approve.
    if state["answers"].get("status") == "abandoned":
        return "record"
    # The posting is gone (M7: an expired Naukri job): nothing to apply to.
    if (state.get("form") or {}).get("status") == "closed":
        return "record"
    # No filler for this form: you apply by hand (M6c).
    if (state.get("form") or {}).get("status") == "handoff":
        return "handoff"
    return "approve"


# --------------------------------------------------------------------------
# handoff: PAUSE while you apply by hand (Workday and the like, or a form that
# needs an account); you say whether you sent it
# --------------------------------------------------------------------------
def handoff(state: ApplicationState) -> dict:
    p = state["packet"]
    payload = {
        "kind": "handoff",
        "job": p["job"],
        "question": "This form is yours to fill. Apply by hand with the tailored résumé, "
        "then answer: applied or skipped.",
        "reason": (state.get("form") or {}).get("reason", ""),
        "resume": {k: p["resume"].get(k) for k in ("status", "file", "pages", "sha256")},
        "packet_hash": state["packet_hash"],
    }
    # LEARN: same rule as every pause: this node only builds the payload and
    # reads the answer. Recording "you applied" is a side effect: it happens
    # in record, after the pause.
    answer: HandoffAnswer = interrupt(payload, response_schema=HandoffAnswer)
    return {"handoff": answer.model_dump(), "events": [f"{utc_now()} handoff: {answer.done}"]}


# --------------------------------------------------------------------------
# approve: PAUSE until you approve or reject THIS packet
# --------------------------------------------------------------------------
def approve(state: ApplicationState) -> dict:
    payload: dict[str, Any] = {
        "kind": "approve",
        "packet": state["packet"],
        "packet_hash": state["packet_hash"],
    }
    # LEARN: response_schema checks the SHAPE of your answer. A rule that needs
    # the state (is this approval for the packet on screen?) is checked here,
    # and a bad answer leads to ANOTHER interrupt() in the same node. Resume
    # values are matched to interrupt() calls by order, so on each resume the
    # earlier calls return their earlier answers and the loop continues.
    while True:
        answer: Decision = interrupt(payload, response_schema=Decision)
        if answer.decision == "reject" or answer.packet_hash == state["packet_hash"]:
            break
        payload = {
            **payload,
            "error": f"that approval was for packet {answer.packet_hash or '(none)'}; "
            f"this packet is {state['packet_hash']}. Review it and answer again.",
        }
    return {
        "approval": {**answer.model_dump(), "at": utc_now()},
        # A fresh decision: forget the outcome of an earlier round (a refill that
        # found the form changed sends you back here).
        "outcome": None,
        "events": [f"{utc_now()} approval: {answer.decision}"],
    }


def route_after_approve(state: ApplicationState) -> Literal["submit", "record"]:
    return "submit" if state["approval"]["decision"] == "approve" else "record"


# The "submit" and "check_sent" nodes live in apply/submit.py (M6b).


# --------------------------------------------------------------------------
# record: final outcome into the domain record
# --------------------------------------------------------------------------
async def _resolve_sent(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    """Your answer to "did it go through?" into the attempt row (safe to repeat)."""
    sent, outcome = state["sent"], dict(state["outcome"])
    services = await get_services(runtime)
    aid = outcome.get("attempt_id")
    if aid is not None and services.attempts is not None:
        current = await asyncio.to_thread(services.attempts.get, aid)
        if current["status"] in ("submit_clicked", "submit_unconfirmed"):
            await asyncio.to_thread(services.attempts.resolve, aid, sent["sent"], sent["note"])
    confirmed = sent["sent"] == "confirmed"
    return {**outcome, "status": "submitted" if confirmed else "not_sent",
            "submitted": confirmed, "confirmed_by": "you"}  # fmt: skip


async def _record_handoff(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    """You applied by hand: a 'confirmed' attempt, so the job is never applied to
    again (safe to repeat: record_manual returns the existing row)."""
    h = state["handoff"]
    if h["done"] != "applied":
        return {"status": "skipped_by_you", "submitted": False}
    aid = None
    app_id = state.get("application_id")
    services = await get_services(runtime) if app_id is not None else None
    if services is not None and services.attempts is not None:
        sha = (state.get("tailored") or {}).get("sha256", "")
        try:
            row = await asyncio.to_thread(
                services.attempts.record_manual, app_id, state["job_id"], state["packet_hash"],
                sha, h["note"],
            )  # fmt: skip
            aid = row["id"]
        except AttemptBlocked as exc:  # an attempt already covers this job
            aid = exc.existing["id"]
    return {"status": "applied_by_you", "submitted": True, "by": "you", "attempt_id": aid}


async def record(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    outcome = state.get("outcome")
    note = ""
    if outcome is not None and outcome.get("status") == "unconfirmed" and state.get("sent"):
        outcome = await _resolve_sent(state, runtime)
        note = state["sent"].get("note", "")
    elif outcome is None and state.get("answers", {}).get("status") == "abandoned":
        outcome = {"status": "rejected_at_questions", "submitted": False}
    elif outcome is None and state.get("handoff"):
        outcome = await _record_handoff(state, runtime)
        note = state["handoff"].get("note", "")
    elif outcome is None and (state.get("form") or {}).get("status") == "closed":
        outcome = {"status": "posting_closed", "submitted": False}
    elif outcome is None:  # rejected before submit
        where = "review" if state.get("review", {}).get("decision") == "reject" else "approval"
        source = state.get("review") if where == "review" else state.get("approval")
        note = (source or {}).get("note", "")
        outcome = {"status": f"rejected_at_{where}", "submitted": False}
    else:
        note = state.get("approval", {}).get("note", "")
    if app_id := state.get("application_id"):
        services = await get_services(runtime)
        ended = outcome["status"].startswith("rejected") or outcome["status"] == "skipped_by_you"
        stage = "rejected" if ended else "done"
        # Safe to repeat: the same UPDATE twice leaves the same row.
        await asyncio.to_thread(
            services.applications.update,
            app_id,
            stage=stage,
            outcome=outcome["status"],
            decision_note=note,
            waiting_kind=None,
            waiting_since=None,
        )
    return {"outcome": outcome, "events": [f"{utc_now()} recorded: {outcome['status']}"]}
