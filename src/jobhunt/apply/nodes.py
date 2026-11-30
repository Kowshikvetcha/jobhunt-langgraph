"""Nodes and routing of the application graph (wiring: graph.py).

    load_job --(qualified)--> tailor ─┐
        └──(anything else)--> review ─┤ (approve)                       ┌─> submit ─┐
                                      ├─> answers ─┴─> fill_form -> prepare -> approve -┤        ├─> record
                                      └─(reject) ─────────────────────────────────────────┴(reject)┘

Rules that keep a paused thread safe (chapter 08):
* An interrupt node only builds a payload and reads the answer. Everything
  before interrupt() runs again on every resume, so nothing there may have a
  side effect.
* Side effects (writing the applications row; the browser in fill_form; in
  M6b, submitting) live in their own nodes, and are written to be safe to repeat.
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
from jobhunt.apply.channels import greenhouse
from jobhunt.apply.form import calling_code, form_plan, packet_form
from jobhunt.apply.state import ApplicationState, Decision
from jobhunt.core.browser import snapshot
from jobhunt.core.context import AppContext, get_services
from jobhunt.core.jobs import utc_now
from jobhunt.tailor.graph import graph as tailor_graph
from jobhunt.tailor.resume import relpath, safe_name

# ATS whose application forms the project will fill (M6). Others: handed to you.
SUPPORTED_CHANNELS = {"greenhouse", "lever", "ashby", "workable", "smartrecruiters",
                      "recruitee", "breezy"}  # fmt: skip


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
        return ["tailor", "answers"]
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
        return ["tailor", "answers"]
    return "record"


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
# in graph.py. It reads job_id, job and channel from this state and writes back
# only `answers`.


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
    if state["channel"] != "greenhouse":
        why = ("this ATS's forms are filled from M6c" if state["channel"] != "handoff"
               else "no form filler for this site: you apply by hand")  # fmt: skip
        return _form_skip("not_supported", why)
    tailored = state.get("tailored") or {}
    if not tailored.get("pdf"):
        why = tailored.get("pdf_error") or tailored.get("reason") or tailored.get("status")
        return _form_skip("blocked", f"no résumé PDF to upload ({why})")
    job = state["job"]
    if not (job.get("board_token") and job.get("ats_job_id")):
        return _form_skip("blocked", "the posting has no Greenhouse board/job id")

    services = await get_services(runtime)
    settings = services.settings
    if services.browser is None:
        return _form_skip("unavailable", "no browser configured")
    root = settings.paths.root
    facts = await asyncio.to_thread(load_facts, settings.paths.facts)
    plan = form_plan(answers, root / tailored["file"])
    url = greenhouse.form_url(job["board_token"], job["ats_job_id"])
    stamp = utc_now().replace(":", "").replace("-", "")[:15]
    folder = settings.paths.artifacts / "forms" / safe_name(state["job_id"]) / stamp
    snaps = settings.paths.artifacts / "snapshots"
    keep = settings.browser.snapshot_keep_days
    # BrowserBusy / BrowserUnavailable are NOT caught: the run stops with the
    # reason on the applications row, and `jobhunt continue` tries again.
    async with services.browser.page() as page:
        try:
            report = await greenhouse.fill_form(
                page, url, plan, country=facts.identity.country,
                calling_code=calling_code(facts.identity.phone, facts.identity.phone_e164),
                screenshot=folder / "form.png",
            )  # fmt: skip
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


def route_after_prepare(state: ApplicationState) -> Literal["approve", "record"]:
    # You chose to give up at the questions pause: nothing left to approve.
    return "record" if state["answers"].get("status") == "abandoned" else "approve"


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
        "events": [f"{utc_now()} approval: {answer.decision}"],
    }


def route_after_approve(state: ApplicationState) -> Literal["submit", "record"]:
    return "submit" if state["approval"]["decision"] == "approve" else "record"


# --------------------------------------------------------------------------
# submit: the only node that may ever have an irreversible effect
# --------------------------------------------------------------------------
async def submit(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    # Gate 1: the approval must be for the packet as it is NOW.
    if state["approval"].get("packet_hash") != state["packet_hash"]:
        return {"outcome": {"status": "refused", "reason": "approval does not match the packet"},
                "events": [f"{utc_now()} submit refused: packet changed"]}  # fmt: skip
    # Gate 2: live only if the THREAD was started live AND this run allows it.
    live = state["mode"] == "live" and getattr(runtime.context, "mode", "dry_run") == "live"
    if not live:
        return {
            "outcome": {"status": "approved_dry_run", "submitted": False},
            "events": [f"{utc_now()} dry run: approved, nothing submitted"],
        }
    # M6b replaces this with the real, crash-safe submit.
    return {
        "outcome": {
            "status": "not_submitted",
            "submitted": False,
            "reason": "live submission is built in M6b",
        },  # fmt: skip
        "events": [f"{utc_now()} live submit not built yet (M6b)"],
    }


# --------------------------------------------------------------------------
# record: final outcome into the domain record
# --------------------------------------------------------------------------
async def record(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    outcome = state.get("outcome")
    note = ""
    if outcome is None and state.get("answers", {}).get("status") == "abandoned":
        outcome = {"status": "rejected_at_questions", "submitted": False}
    elif outcome is None:  # rejected before submit
        where = "review" if state.get("review", {}).get("decision") == "reject" else "approval"
        source = state.get("review") if where == "review" else state.get("approval")
        note = (source or {}).get("note", "")
        outcome = {"status": f"rejected_at_{where}", "submitted": False}
    else:
        note = state.get("approval", {}).get("note", "")
    if app_id := state.get("application_id"):
        services = await get_services(runtime)
        stage = "rejected" if outcome["status"].startswith("rejected") else "done"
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
