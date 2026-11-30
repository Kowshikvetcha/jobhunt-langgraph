"""State of an application thread, and the shapes of the human answers.

LEARN: everything in here is saved by the checkpointer after every step and
may wait for days, so it is plain JSON-friendly data (dicts, strings, numbers)
and it carries `mode`: whether this attempt may ever submit is decided when the
thread starts and is part of its saved state — NOT taken from the run's
context, which is not checkpointed and could differ on a later resume.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, NotRequired

from pydantic import BaseModel, Field
from typing_extensions import TypedDict


class Decision(BaseModel):
    """Your answer to a review or approval pause.

    LEARN: passed as `interrupt(..., response_schema=Decision)`. LangGraph
    validates the resume value against it: an invalid answer raises
    pydantic.ValidationError, nothing is saved, and the thread keeps waiting.
    """

    decision: Literal["approve", "reject"]
    note: str = ""
    # For an approval: the hash of the packet you looked at. The approval is
    # bound to that exact packet (ADR-020).
    packet_hash: str = Field(default="", description="hash shown with the packet you approved")


class HandoffAnswer(BaseModel):
    """Your answer when you apply by hand (M6c): did you send it, or skip the job?"""

    done: Literal["applied", "skipped"]
    note: str = ""


class ApplicationInput(TypedDict, total=False):
    job_id: str
    mode: Literal["dry_run", "live"]
    application_id: int  # row in the applications table (absent in Studio runs)


class ApplicationState(TypedDict):
    job_id: str
    mode: Literal["dry_run", "live"]
    application_id: NotRequired[int]
    job: NotRequired[dict[str, Any]]  # title, company, location, url, ats ids
    triage: NotRequired[dict[str, Any]]  # verdict, reason, fit score, top gaps
    channel: NotRequired[str]  # the ATS that hosts the form, or "handoff"
    reading: NotRequired[dict[str, Any]]  # the form as read from the page (M6c)
    review: NotRequired[dict[str, Any]]  # your decision on a job triage could not settle
    tailored: NotRequired[dict[str, Any]]  # résumé for this job (M5)
    answers: NotRequired[dict[str, Any]]  # screening answers (M4)
    form: NotRequired[dict[str, Any]]  # the form as filled and read back (M6a)
    packet: NotRequired[dict[str, Any]]  # everything the approval shows
    packet_hash: NotRequired[str]
    approval: NotRequired[dict[str, Any]]
    outcome: NotRequired[dict[str, Any] | None]  # None again when you decide afresh
    sent: NotRequired[dict[str, Any]]  # your answer to "did it go through?" (M6b)
    handoff: NotRequired[dict[str, Any]]  # you applied by hand, or skipped (M6c)
    # An audit trail: every node appends one line; the reducer concatenates.
    events: Annotated[list[str], operator.add]
