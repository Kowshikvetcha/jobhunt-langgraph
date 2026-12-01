"""Channels: the code that fills one kind of application form (M6).

    greenhouse   questions from Greenhouse's API; its widgets are known (M6a)
    portal       Lever, Ashby, Workable, SmartRecruiters, Recruitee, Breezy:
                 questions read from the page itself (M6c)
    naukri       no form before the click: Apply, then a drawer of questions
                 answered after your approval (M7, apply/channels/naukri.py;
                 driven by apply/submit.py: _apply_on_naukri)
    handoff      no filler (Workday and the like, or a form that needs an
                 account): you apply by hand, the thread waits for you (M6c)

Both form filler modules offer the same calls — fill_form(page, url, plan, ...),
submit_button(page), wait_outcome(page, timeout), enter_code(page, code) — so
fill_form and submit (apply/nodes.py, apply/submit.py) work with either.
Naukri has its own path in both nodes.
"""

from __future__ import annotations

from types import ModuleType
from typing import Any


def module(channel: str) -> ModuleType:
    from jobhunt.apply.channels import greenhouse, portal

    return greenhouse if channel == "greenhouse" else portal


def target(state: dict[str, Any], facts: Any) -> tuple[ModuleType, str, dict[str, Any]]:
    """(the channel's module, the form's URL, its fill options) for this thread."""
    from jobhunt.apply.channels import greenhouse, portal
    from jobhunt.apply.form import calling_code

    ident = facts.identity
    if state["channel"] == "greenhouse":
        job = state["job"]
        url = greenhouse.form_url(job["board_token"], job["ats_job_id"])
        return (
            greenhouse,
            url,
            {
                "country": ident.country,
                "calling_code": calling_code(ident.phone, ident.phone_e164),
                # the race select may hide behind this one (answered first)
                "hispanic": facts.eeo.hispanic if facts.eeo.mode == "answer" else "",
            },
        )
    reading = state.get("reading") or {}
    return (
        portal,
        reading.get("url", ""),
        {
            "allowed": tuple(reading.get("allowed") or ()),
            "reveal": reading.get("reveal"),
            # a form abroad gets the number with its country code
            "phone_intl": ident.phone_e164,
        },
    )
