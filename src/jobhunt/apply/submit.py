"""The submit node: the only code that can send an application (M6b, ADR-030).

    approve --(approve)--> submit --(confirmed / refused / dry run)--> record
                              |--(clicked, no confirmation)--> check_sent (PAUSE) --> record
                              |--(form changed since approval)--> fill_form -> ... -> approve
                              '--(Naukri asked a new question)--> answers_again -> ... -> approve

Everything happens in ONE node because a browser page cannot survive a
checkpoint, and a security code can take minutes to arrive. The node is
written so that running it again is always safe:

1. Its first lines read this application's last attempt. A recorded click
   (submit_clicked / submit_unconfirmed) is NEVER clicked again: the node asks
   you whether it went through. A 'started' attempt left by a run that died
   never clicked (the click is recorded first): it is closed as not_sent.
2. Gates, all before anything is claimed: the approval is for this exact
   packet; the thread was started live AND this run carries your submit
   permission; the [submit] switch is on; the approved form read back
   cleanly; few unresolved attempts; not already applied to this posting
   elsewhere; Gmail readable.
3. Claim an attempt (SQLite refuses a second blocking one for the job).
4. Refill the form and read it back. Anything different from what you
   approved -> nothing is clicked; the form goes back to you.
5. Record 'submit_clicked' (synchronous=FULL), THEN click. From here on every
   error ends as 'submit_unconfirmed', never as a raised exception.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import BaseModel

from jobhunt.answers.facts import load_facts
from jobhunt.answers.questions import Question
from jobhunt.answers.resolvers import match_option, norm_label
from jobhunt.apply import channels
from jobhunt.apply.channels import naukri as naukri_ch
from jobhunt.apply.form import form_plan
from jobhunt.apply.state import ApplicationState
from jobhunt.core.attempts import HUMAN_ONLY, AttemptBlocked
from jobhunt.core.browser import snapshot
from jobhunt.core.context import AppContext, get_services
from jobhunt.core.jobs import utc_now
from jobhunt.discover.sources.naukri import job_id_from_url
from jobhunt.tailor.resume import relpath, safe_name


class SentAnswer(BaseModel):
    """Your answer to "did it go through?" (check your email / the company's site)."""

    sent: Literal["confirmed", "not_sent"]
    note: str = ""


def compare_readback(approved: list[dict[str, Any]], fresh: dict[str, Any]) -> list[str]:
    """What the refilled form does differently from the one you approved."""
    diffs = list(fresh.get("problems", []))
    by_label = {f["label"]: f for f in fresh.get("fields", [])}
    for a in approved:
        f = by_label.get(a["label"])
        if f is None:
            diffs.append(f"{a['label']}: no longer filled")
        elif a["ok"] and f["ok"] and f["got"] != a["got"]:
            diffs.append(
                f"{a['label']}: now holds {f['got'][:40]!r}, you approved {a['got'][:40]!r}"
            )
    return diffs


def _out(status: str, reason: str = "", **extra: Any) -> dict:
    submitted = {"submitted": True, "unconfirmed": None}.get(status, False)
    outcome = {"status": status, "submitted": submitted, **({"reason": reason} if reason else {}),
               **extra}  # fmt: skip
    line = f"{utc_now()} submit: {status}" + (f" ({reason})" if reason else "")
    return {"outcome": outcome, "events": [line]}


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


async def submit(state: ApplicationState, runtime: Runtime[AppContext]) -> dict:
    # Gate 1: the approval must be for the packet as it is NOW.
    if state["approval"].get("packet_hash") != state["packet_hash"]:
        return _out("refused", "the approval does not match the packet")
    ctx = runtime.context
    # Gate 2: a dry-run thread or run never submits.
    if state["mode"] != "live" or getattr(ctx, "mode", "dry_run") != "live":
        return {"outcome": {"status": "approved_dry_run", "submitted": False},
                "events": [f"{utc_now()} dry run: approved, nothing submitted"]}  # fmt: skip

    app_id = state.get("application_id")
    if app_id is None:  # Studio or a bare call: no record to track an attempt in
        return _out("refused", "no applications record to track the attempt")
    services = await get_services(runtime)
    attempts, settings = services.attempts, services.settings
    if attempts is None:
        return _out("refused", "no attempts store")

    # LEARN: the first lines make a re-run safe. A recorded click is never
    # repeated, whatever crashed and however this node got here again.
    prior = await asyncio.to_thread(attempts.latest_for_application, app_id)
    if prior and prior["status"] in HUMAN_ONLY:
        return _out("unconfirmed", "a click was already recorded: never clicked twice",
                    attempt_id=prior["id"])  # fmt: skip
    if prior and prior["status"] == "confirmed":
        return _out("submitted", attempt_id=prior["id"], confirmation_url=prior["confirmation_url"])
    if prior and prior["status"] == "started":  # this thread's earlier run died before a click
        await asyncio.to_thread(attempts.finish, prior["id"], "not_sent",
                                detail="the previous run stopped before the click")  # fmt: skip

    # Gate 3: your permission for THIS run (only `approve --submit` / `continue --submit`).
    if not getattr(ctx, "allow_submit", False):
        return _out("not_submitted", "this run was not started with your submit permission")
    # Gate 4: the master switch.
    if not settings.submit.enabled:
        return _out("submit_disabled", "[submit] enabled is false in your settings")
    # Gate 5: what you approved must have been a clean fill (Naukri: an Apply
    # button ready; its questions come after the click).
    form = state.get("form") or {}
    naukri = state["channel"] == "naukri"
    if form.get("status") != ("ready" if naukri else "filled"):
        return _out("refused", f"the approved form was not filled cleanly ({form.get('status')})")
    tailored = state.get("tailored") or {}
    resume = settings.paths.root / tailored.get("file", "")
    if await asyncio.to_thread(_file_sha, resume) != tailored.get("sha256"):
        return _out("refused", "the résumé file changed since you approved it")
    # Gate 6: unresolved attempts.
    blockers = await asyncio.to_thread(attempts.open_blockers)
    if len(blockers) > settings.submit.max_open_blockers:
        ids = ", ".join(f"#{b['id']}" for b in blockers[:6])
        return _out("refused", f"{len(blockers)} attempts wait for your answer ({ids}): "
                               "resolve them first (`jobhunt sent`)")  # fmt: skip
    # Gate 7: the same posting under another id.
    job = state["job"]
    dup = await asyncio.to_thread(attempts.already_applied, state["job_id"], job["company"],
                                  job["title"])  # fmt: skip
    if dup:
        return _out("refused", f"already applied: attempt #{dup['id']} ({dup['job_id']})")
    # Gate 8: Gmail (a security code may be emailed after the click; Naukri
    # never sends one for an application).
    if settings.submit.require_gmail and not naukri:
        if services.gmail is None:
            return _out("refused", "Gmail is not configured ([gmail] token_path)")
        ok, detail = await asyncio.to_thread(services.gmail.health)
        if not ok:
            return _out("refused", detail)

    # Claim. SQLite's partial unique index refuses a second blocking attempt.
    await asyncio.to_thread(attempts.expire_stale, state["job_id"],
                            settings.submit.stale_started_minutes)  # fmt: skip
    claim = (app_id, state["job_id"], state["packet_hash"], tailored.get("sha256", ""))
    try:
        attempt = await asyncio.to_thread(attempts.claim, *claim)
    except AttemptBlocked as exc:
        return _out("refused", f"blocked by attempt #{exc.existing['id']} "
                               f"({exc.existing['status']})")  # fmt: skip
    if naukri:
        return await _apply_on_naukri(state, services, attempt, resume, runtime.store)
    return await _fill_and_click(state, services, attempt, resume)


async def _fill_and_click(state: ApplicationState, services: Any, attempt: dict,
                          resume: Path) -> dict:  # fmt: skip
    settings, attempts = services.settings, services.attempts
    root, job = settings.paths.root, state["job"]
    facts = await asyncio.to_thread(load_facts, settings.paths.facts)
    plan = form_plan(state["answers"], resume)
    # LEARN: the same protocol for every channel; only the page code differs
    # (apply/channels: greenhouse, or the generic portal filler, M6c).
    ch, url, options = channels.target(state, facts)
    stamp = utc_now().replace(":", "").replace("-", "")[:15]
    folder = settings.paths.artifacts / "submits" / safe_name(state["job_id"]) / stamp
    snaps = settings.paths.artifacts / "snapshots"
    aid = attempt["id"]
    clicked = False
    async with services.browser.page(headless=settings.browser.submit_headless) as page:
        try:
            fresh = await ch.fill_form(page, url, plan, screenshot=folder / "before_click.png",
                                       **options)  # fmt: skip
            if fresh["status"] in ("refused", "error"):
                raise RuntimeError(fresh.get("reason") or fresh["status"])
            diffs = compare_readback(state["packet"]["form"].get("fields", []), fresh)
            if diffs:
                why = "; ".join(diffs)[:600]
                await snapshot(page, snaps, state["job_id"], "submit_changed", note=why)
                await asyncio.to_thread(attempts.finish, aid, "not_sent",
                                        detail=f"refused before the click: {why}")  # fmt: skip
                return _out("changed", f"the form differs from what you approved: {why}",
                            attempt_id=aid)  # fmt: skip
            button = await ch.submit_button(page)
        except Exception as exc:  # still BEFORE the click: nothing was sent
            why = (str(exc).strip().splitlines() or [type(exc).__name__])[0][:200]
            await snapshot(page, snaps, state["job_id"], "submit_refused", note=why)
            await asyncio.to_thread(attempts.finish, aid, "not_sent",
                                    detail=f"refused before the click: {why}")  # fmt: skip
            return _out("refused", f"before the click: {why}", attempt_id=aid)

        # LEARN: record the click BEFORE making it. If the process dies between
        # these two lines, the row says "clicked" and you are asked; the other
        # order could silently send a second application.
        await asyncio.to_thread(attempts.mark_clicked, aid)
        clicked = True
        clicked_at = time.time()
        status, text, code, notes = "submit_unconfirmed", "", None, []
        try:
            await button.click()
            seen, text = await ch.wait_outcome(page, settings.submit.confirm_timeout_seconds)
            if seen == "otp":
                code = await _wait_for_code(services, clicked_at, job["company"])
                if code:
                    await asyncio.to_thread(attempts.record_otp, code, aid)
                    await ch.enter_code(page, code)
                    # seen live: 20 s after the code, the button was still spinning
                    seen, text = await ch.wait_outcome(
                        page, settings.submit.after_code_timeout_seconds
                    )
                else:
                    notes.append("no security code arrived in time")
            if seen == "confirmed":
                status = "confirmed"
            elif seen == "form_error":
                notes.append(f"the site refused the form: {text}")
            else:
                notes.append("no confirmation seen")
        except Exception as exc:  # after the click: unconfirmed, never raised
            notes.append(f"error after the click: {str(exc).splitlines()[0][:160]}")
        shot = folder / "after_click.png"
        try:
            await asyncio.to_thread(shot.parent.mkdir, parents=True, exist_ok=True)
            await page.screenshot(path=str(shot), full_page=True, timeout=10_000)
        except Exception:
            shot = None
        final_url = page.url
    # LEARN: no thank-you page is not "not sent". Every live Greenhouse submit
    # so far was confirmed by a "Thank you for applying to <company>" mail
    # 20-80 s after the click, after the page wait had given up. Look for that
    # mail (the browser is closed by now) before asking you. Never when the
    # emailed code was not entered: then the form cannot have gone through
    # from here, and a receipt would come from somewhere else.
    refused = any(n.startswith("the site refused the form") for n in notes)
    if (
        status != "confirmed"
        and not refused  # the site said no: no receipt can be on its way
        and "no security code arrived in time" not in notes
        and (subject := await _wait_for_receipt(services, clicked_at, job["company"]))
    ):
        status, text = "confirmed", text or subject
        notes = [n for n in notes if n != "no confirmation seen"]
        notes.append(f"confirmed by the company's email: {subject[:120]}")
    await asyncio.to_thread(
        attempts.finish, aid, status, confirmation_url=final_url,
        confirmation_text=text[-1000:], otp=code, detail="; ".join(notes) or None,
    )  # fmt: skip
    assert clicked
    extra = {"attempt_id": aid, "confirmation_url": final_url,
             "screenshot": relpath(shot, root) if shot else ""}  # fmt: skip
    if status == "confirmed":
        return _out("submitted", **extra)
    return _out("unconfirmed", "; ".join(notes), **extra)


# --------------------------------------------------------------------------
# Naukri (M7, ADR-036): the Apply click, then its question drawer
# --------------------------------------------------------------------------
NOT_APPLY = {"applied": "Naukri already shows this job as applied",
             "closed": "the posting is no longer on Naukri",
             "company_site": "the posting now sends you to the company's site"}  # fmt: skip


def _first_line(exc: BaseException) -> str:
    return (str(exc).strip().splitlines() or [type(exc).__name__])[0][:200]


async def _drawer_answerer(state: ApplicationState, services: Any,
                           store: Any) -> Callable:  # fmt: skip
    """What may answer a question in Naukri's drawer, AFTER your approval:
    1. the answer you approved for that very question (an earlier round),
    2. rules over data/facts.toml, 3. your saved answers. Never an LLM: you
    have not seen what it would say (ADR-036)."""
    from jobhunt.answers.nodes import _profile_text, rules_then_bank

    items = (state.get("answers") or {}).get("items", [])
    approved = {norm_label(i["label"]): i for i in items if i["status"] == "ok"}
    profile = await _profile_text(services.settings)
    job = state["job"]

    async def answer(q: naukri_ch.DrawerQuestion) -> tuple[Any, str]:
        if (item := approved.get(norm_label(q.label))) is not None:
            value = item["answer"]
            if not q.options:
                return value, "you approved it"
            wanted = value if isinstance(value, list) else [value]
            fits = [match_option(q.options, str(v)) for v in wanted]
            if all(fits):
                return (fits if q.kind == "multiselect" else fits[0]), "you approved it"
        question = Question(id="naukri", label=q.label, required=not q.optional, kind=q.kind,
                            options=q.options, section="custom")  # fmt: skip
        got, _ = await rules_then_bank(question, 0, job, services, store, profile)
        if got is not None:
            return got["answer"], got["source"]
        return None, "no approved answer, rule or saved answer covers it"

    return answer


def _with_question(reading: dict[str, Any], at: dict[str, Any]) -> dict[str, Any]:
    """The reading plus the question Naukri asked, for the answers subgraph."""
    qs = list(reading.get("questions") or [])
    key = norm_label(at["label"])
    if not any(norm_label(q["label"]) == key for q in qs):
        qid = "naukri:" + hashlib.sha1(key.encode()).hexdigest()[:10]
        qs.append({"id": qid, "label": at["label"], "required": True, "kind": at["kind"],
                   "options": at["options"], "section": "custom"})  # fmt: skip
    return {**reading, "questions": qs}


async def _shot(page: Any, path: Path) -> Path | None:
    try:
        await asyncio.to_thread(path.parent.mkdir, parents=True, exist_ok=True)
        await page.screenshot(path=str(path), timeout=10_000)
        return path
    except Exception:
        return None


async def _apply_on_naukri(state: ApplicationState, services: Any, attempt: dict,
                           resume: Path, store: Any) -> dict:  # fmt: skip
    settings, attempts = services.settings, services.attempts
    cfg, root, job = settings.naukri, settings.paths.root, state["job"]
    url = job["url"]
    job_id = job.get("ats_job_id") or job_id_from_url(url)
    answer = await _drawer_answerer(state, services, store)
    stamp = utc_now().replace(":", "").replace("-", "")[:15]
    folder = settings.paths.artifacts / "submits" / safe_name(state["job_id"]) / stamp
    snaps = settings.paths.artifacts / "snapshots"
    aid = attempt["id"]
    async with services.browser.page(attach=True) as page:
        try:
            st = await naukri_ch.reread(page, url, job_id)
            if st["problem"]:
                raise RuntimeError(st["problem"])
            if st["state"] != "apply":
                raise RuntimeError(NOT_APPLY.get(st["state"], "the job page shows no Apply button"))
        except Exception as exc:  # BEFORE the click: nothing was sent
            why = _first_line(exc)
            await snapshot(page, snaps, state["job_id"], "submit_refused", note=why)
            await asyncio.to_thread(attempts.finish, aid, "not_sent",
                                    detail=f"refused before the click: {why}")  # fmt: skip
            return _out("refused", f"before the click: {why}", attempt_id=aid)
        await _shot(page, folder / "before_click.png")

        # LEARN: on Naukri the Apply click may BE the application (a job with
        # no questions). So it is recorded first, like any submit click (M6b).
        await asyncio.to_thread(attempts.mark_clicked, aid)
        try:
            await naukri_ch.click_apply(page)
            result = await naukri_ch.run_drawer(page, answer, resume=resume,
                                                max_steps=cfg.drawer_max_steps,
                                                wait_s=cfg.drawer_wait_seconds)  # fmt: skip
        except Exception as exc:  # after the click: never raised
            result = naukri_ch.DrawerResult("unclear", f"error after the click: {_first_line(exc)}")
        shot = await _shot(page, folder / "after_click.png")
        after: dict[str, str] | None = None
        if result.outcome != "applied":
            # What does Naukri say now? The job page is the evidence.
            try:
                after = await naukri_ch.reread(page, url, job_id)
            except Exception as exc:
                after = {"state": "unknown", "problem": _first_line(exc)}
            if after["state"] != "applied":
                await snapshot(page, snaps, state["job_id"], f"naukri_{result.outcome}",
                               note=result.evidence)  # fmt: skip
        final_url = page.url

    extra = {"attempt_id": aid, "confirmation_url": final_url,
             "screenshot": relpath(shot, root) if shot else "",
             "drawer": {"steps": result.steps, "evidence": result.evidence}}  # fmt: skip
    if result.outcome == "applied" or (after and after["state"] == "applied"):
        text = result.evidence if result.outcome == "applied" else "the job page shows Applied"
        await asyncio.to_thread(attempts.finish, aid, "confirmed", confirmation_url=final_url,
                                confirmation_text=text)  # fmt: skip
        return _out("submitted", **extra)
    if result.outcome == "stopped" and after and after["state"] == "apply":
        # LEARN: the one automatic "not sent" after a click (ADR-036): the drawer
        # was closed before its Save AND Naukri's own page offers Apply again.
        why = f"{result.evidence}; closed before its Save, and the job page offers Apply again"
        await asyncio.to_thread(attempts.withdrawn, aid, why)
        at = result.stopped_at
        if at and at.get("ask"):
            out = _out("new_questions", f"Naukri asked {at['label']!r} ({at['why']}): "
                                        "nothing was sent", **extra)  # fmt: skip
            # The question joins the reading; answers_again asks you (or a rule,
            # your bank or a checked LLM proposal answers it), then you approve again.
            out["reading"] = _with_question(state.get("reading") or {}, at)
            return out
        return _out("refused", f"{result.evidence}; nothing was sent", **extra)
    # Anything else after the click: only you can say whether it went through.
    seen = f"; the job page shows {after['state']}" if after else ""
    detail = f"{result.evidence}{seen}"
    await asyncio.to_thread(attempts.finish, aid, "submit_unconfirmed",
                            confirmation_url=final_url, detail=detail[:900])  # fmt: skip
    return _out("unconfirmed", detail, **extra)


async def _wait_for_code(services: Any, since: float, company: str) -> str | None:
    cfg = services.settings.submit
    deadline = time.monotonic() + cfg.otp_timeout_seconds
    used = await asyncio.to_thread(services.attempts.otp_used)
    while time.monotonic() < deadline:
        code = await asyncio.to_thread(services.gmail.security_code, since, company, used)
        if code:
            return code
        await asyncio.sleep(cfg.otp_poll_seconds)
    return None


async def _wait_for_receipt(services: Any, since: float, company: str) -> str | None:
    cfg = services.settings.submit
    reader = getattr(services, "gmail", None)
    if reader is None or not hasattr(reader, "receipt") or cfg.receipt_timeout_seconds <= 0:
        return None
    deadline = time.monotonic() + cfg.receipt_timeout_seconds
    while True:
        try:
            subject = await asyncio.to_thread(reader.receipt, since, company)
        except Exception:
            return None  # Gmail trouble: you are asked, as before
        if subject:
            return subject
        if time.monotonic() >= deadline:
            return None
        await asyncio.sleep(cfg.otp_poll_seconds)


def route_after_submit(
    state: ApplicationState,
) -> Literal["check_sent", "fill_form", "answers_again", "record"]:
    status = state["outcome"]["status"]
    if status == "unconfirmed":
        return "check_sent"
    if status == "changed":
        return "fill_form"  # refill -> new packet -> your approval again
    if status == "new_questions":
        return "answers_again"  # Naukri asked something new (M7): answer -> approve again
    return "record"


# --------------------------------------------------------------------------
# check_sent: PAUSE — the button was clicked but no confirmation was seen
# --------------------------------------------------------------------------
def check_sent(state: ApplicationState) -> dict:
    o = state["outcome"]
    payload = {
        "kind": "check_sent",
        "job": {k: state["job"].get(k) for k in ("title", "company", "location", "url")},
        "attempt_id": o.get("attempt_id"),
        "question": "The submit button was clicked, but no confirmation was seen. "
        "Did the application go through? Check your email and the company's site.",
        "detail": o.get("reason", ""),
        "screenshot": o.get("screenshot", ""),
    }
    answer: SentAnswer = interrupt(payload, response_schema=SentAnswer)
    return {"sent": answer.model_dump(), "events": [f"{utc_now()} you said: {answer.sent}"]}
