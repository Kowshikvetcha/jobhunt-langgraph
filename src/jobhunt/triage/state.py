"""State of the triage graph and the payloads of its three fan-outs.

As in discover (ADR-011), job descriptions and full assessments are NOT carried
in state: tasks get ids and hashes, read texts from the database, and the
barrier nodes (apply_rules, review, finish) write verdicts as they go.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, NotRequired

from typing_extensions import TypedDict


def add_counts(left: dict[str, int] | None, right: dict[str, int] | None) -> dict[str, int]:
    """LEARN: a CUSTOM REDUCER. A reducer is any function (current, update) -> new.
    Several nodes report counts ({"skipped": 12}); this one adds them up per key,
    so no node needs to know what the others already counted."""
    out = dict(left or {})
    for key, value in (right or {}).items():
        out[key] = out.get(key, 0) + value
    return out


class JDTask(TypedDict):
    job_id: str
    ats: str
    token: str
    ats_job_id: str


class FitTask(TypedDict):
    """One job for the fit assessment. Every field that changes the answer is
    here, because the LLM cache key is computed from this payload."""

    job_id: str
    title: str
    company: str
    location: str
    jd_hash: str
    profile_hash: str
    model: str


class JudgeTask(FitTask):
    fit: dict[str, Any]
    fit_score: int
    judge_model: str


class TriageInput(TypedDict, total=False):
    limit: int  # look at no more than this many jobs (newest first); 0 = all
    job_ids: list[str]  # only these jobs (e.g. to re-check one)
    retriage: bool  # also jobs already decided under the current settings
    llm: bool  # False: rules only (gate "pass" becomes "qualified")


class TriageOutput(TypedDict):
    run_id: str
    summary: dict[str, Any]


class TriageState(TypedDict):
    # input
    limit: NotRequired[int]
    job_ids: NotRequired[list[str]]
    retriage: NotRequired[bool]
    llm: NotRequired[bool]
    # set by select_jobs
    run_id: NotRequired[str]
    rules_version: NotRequired[str]
    profile_hash: NotRequired[str]
    spent_at_start: NotRequired[float]
    title_passed: NotRequired[list[str]]
    need_jd: NotRequired[list[JDTask]]
    # set by apply_rules / review
    fit_tasks: NotRequired[list[FitTask]]
    borderline: NotRequired[list[JudgeTask]]
    # merged from parallel tasks (one small record per job)
    jd_fetched: Annotated[list[dict[str, Any]], operator.add]
    assessments: Annotated[list[dict[str, Any]], operator.add]
    judgements: Annotated[list[dict[str, Any]], operator.add]
    counts: Annotated[dict[str, int], add_counts]
    summary: NotRequired[dict[str, Any]]
