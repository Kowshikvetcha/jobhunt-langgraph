"""State of the tracker graph (M8).

What is deliberately NOT here: mail bodies. As postings in discover
(ADR-011), they stay out of state and out of traces: `classify` reads each
body from Gmail itself and writes its result to the database, and state
carries ids and small records only (ADR-038).
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, NotRequired

from typing_extensions import TypedDict


class TrackerInput(TypedDict, total=False):
    days: int  # read this many days back, instead of from where the last run ended
    limit: int  # at most this many messages (default: [tracker] max_messages)
    llm: bool  # sort job-related mail with the LLM (default: [tracker] llm)


class TrackerOutput(TypedDict):
    run_id: str
    summary: dict[str, Any]


class ClassifyTask(TypedDict):
    """The `Send` payload: one batch of mail ids for one LLM call."""

    ids: list[str]
    run_id: str


class TrackerState(TypedDict):
    days: NotRequired[int]
    limit: NotRequired[int]
    llm: NotRequired[bool]
    run_id: NotRequired[str]
    since_epoch: NotRequired[int]
    until_epoch: NotRequired[int | None]
    fetched: NotRequired[int]
    ignored: NotRequired[int]
    chunks: NotRequired[list[list[str]]]
    # One small record per mail a classify task handled: {id, status, category | why}.
    # A reducer, because the batches run in parallel (chapter 03).
    sorted: Annotated[list[dict[str, Any]], operator.add]
    matched: NotRequired[list[dict[str, Any]]]
    summary: NotRequired[dict[str, Any]]
