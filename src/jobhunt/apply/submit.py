"""The submit node: the only code that can send an application (M6b, ADR-030).

    approve --(approve)--> submit --(confirmed / refused / dry run)--> record
                              |--(clicked, no confirmation)--> check_sent (PAUSE) --> record
                              '--(form changed since approval)--> fill_form -> ... -> approve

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
from pathlib import Path
from typing import Any, Literal

from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import BaseModel

from jobhunt.answers.facts import load_facts
from jobhunt.apply.channels import greenhouse
from jobhunt.apply.form import calling_code, form_plan
from jobhunt.apply.state import ApplicationState
from jobhunt.core.attempts import HUMAN_ONLY, AttemptBlocked
from jobhunt.core.browser import snapshot
from jobhunt.core.context import AppContext, get_services
from jobhunt.core.jobs import utc_now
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
    # Gate 5: what you approved must have been a clean fill.
    form = state.get("form") or {}
    if form.get("status") != "filled":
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
    # Gate 8: Gmail (a security code may be emailed after the click).
    if settings.submit.require_gmail:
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
    return await _fill_and_click(state, services, attempt, resume)


async def _fill_and_click(state: ApplicationState, services: Any, attempt: dict,
                          resume: Path) -> dict:  # fmt: skip
    settings, attempts = services.settings, services.attempts
    root, job = settings.paths.root, state["job"]
    facts = await asyncio.to_thread(load_facts, settings.paths.facts)
    plan = form_plan(state["answers"], resume)
    url = greenhouse.form_url(job["board_token"], job["ats_job_id"])
    stamp = utc_now().replace(":", "").replace("-", "")[:15]
    folder = settings.paths.artifacts / "submits" / safe_name(state["job_id"]) / stamp
    snaps = settings.paths.artifacts / "snapshots"
    aid = attempt["id"]
    clicked = False
    async with services.browser.page(headless=settings.browser.submit_headless) as page:
        try:
            fresh = await greenhouse.fill_form(
                page, url, plan, country=facts.identity.country,
                calling_code=calling_code(facts.identity.phone, facts.identity.phone_e164),
                screenshot=folder / "before_click.png",
            )  # fmt: skip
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
            button = await greenhouse.submit_button(page)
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
            seen, text = await greenhouse.wait_outcome(
                page, settings.submit.confirm_timeout_seconds
            )
            if seen == "otp":
                code = await _wait_for_code(services, clicked_at, job["company"])
                if code:
                    await asyncio.to_thread(attempts.record_otp, code, aid)
                    await greenhouse.enter_code(page, code)
                    seen, text = await greenhouse.wait_outcome(
                        page, settings.submit.confirm_timeout_seconds
                    )
                else:
                    notes.append("no security code arrived in time")
            if seen == "confirmed":
                status = "confirmed"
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


def route_after_submit(state: ApplicationState) -> Literal["check_sent", "fill_form", "record"]:
    status = state["outcome"]["status"]
    if status == "unconfirmed":
        return "check_sent"
    if status == "changed":
        return "fill_form"  # refill -> new packet -> your approval again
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
