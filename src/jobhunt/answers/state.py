"""State of the answers subgraph.

LEARN: a SUBGRAPH has its own state schema. Added to the application graph as
a node, it receives the parent's state keys named in its input schema
(job_id, job, channel, reading) and returns only the keys in its output schema
(answers). Everything else here — the questions, per-question results, your
replies — stays inside the subgraph (docs/learn/10-subgraphs.md).
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, NotRequired

from pydantic import BaseModel
from typing_extensions import TypedDict

from jobhunt.answers.questions import Question


class AnswerItem(TypedDict):
    id: str
    label: str
    kind: str
    required: bool
    options: list[str]
    section: str
    status: Literal["ok", "ask", "skip"]
    answer: Any  # str, list[str] for multiselect, or None
    source: str  # "facts:...", "bank (0.91)", "llm (checked)", "you", ...
    detail: str  # evidence, or why it is asked
    order: int


class QuestionsReply(BaseModel):
    """Your answers to the batched questions (the pause's response schema)."""

    answers: dict[str, str | list[str]] = {}
    abandon: bool = False  # give up this application instead


class AnswersInput(TypedDict):
    job_id: str
    job: dict[str, Any]
    channel: str
    reading: NotRequired[dict[str, Any]]  # the form as read from the page (M6c)


class AnswersOutput(TypedDict):
    answers: dict[str, Any]


class AnswersState(TypedDict):
    job_id: str
    job: dict[str, Any]
    channel: str
    reading: NotRequired[dict[str, Any]]
    questions: NotRequired[list[Question]]
    question_source: NotRequired[str]
    from_page: NotRequired[bool]  # question ids are the page's field keys
    resolved: Annotated[list[AnswerItem], operator.add]
    given: NotRequired[dict[str, Any]]
    abandoned: NotRequired[bool]
    answers: NotRequired[dict[str, Any]]


class ResolveTask(TypedDict):
    question: Question
    job: dict[str, Any]
    order: int
