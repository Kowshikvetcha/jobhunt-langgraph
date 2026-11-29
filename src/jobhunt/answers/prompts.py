"""LLM proposals for questions no rule or saved answer covers, and the judge's check.

Only for non-sensitive questions (never legal, salary or self-identification),
only from your masked profile (data/profile.md), and a proposal is used only if
the judge finds every claim in it stated in the profile. Anything else is asked.
"""

from __future__ import annotations

from typing import Any, Literal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

PROMPT_VERSION = "answer-v1"

RULES = """\
You fill in ONE question of a job application for the candidate, using ONLY the
candidate profile. Never invent experience, numbers, employers, dates, places or
preferences that the profile does not state.
- A choice question: answer with exactly one of the options, copied verbatim.
- If the profile does not clearly support an answer, return answer "" and
  confidence "low". A preference (location, schedule, availability) the profile
  does not state is NOT supported.
- Free text: at most 3 short sentences, first person, plain and factual.
"""


class Proposal(BaseModel):
    """A proposed answer to one application question."""

    answer: str = Field(description="The answer, or '' if the profile does not support one")
    confidence: Literal["high", "low"]
    evidence: str = Field(description="The profile fact(s) the answer rests on, quoted briefly")


class AnswerCheck(BaseModel):
    """A judge's check of a proposed answer."""

    supported: bool = Field(description="True only if every claim in the answer is in the profile")
    reason: str = Field(description="One sentence")


def _question_text(job: dict[str, Any], question: dict[str, Any]) -> str:
    options = "".join(f"\n  - {o}" for o in question["options"])
    return (
        f"JOB: {job.get('title')} at {job.get('company')}\n"
        f"QUESTION ({question['kind']}): {question['label']}"
        + (f"\nOPTIONS:{options}" if options else "")
    )


def propose_messages(profile: str, job: dict, question: dict) -> list[BaseMessage]:
    return [
        SystemMessage(RULES),
        HumanMessage(f"CANDIDATE PROFILE:\n{profile}\n\n{_question_text(job, question)}"),
    ]


def check_messages(profile: str, job: dict, question: dict, answer: str) -> list[BaseMessage]:
    return [
        SystemMessage(
            "You check an answer another model wrote for a job application, under these "
            f"rules:\n\n{RULES}\nIs every claim in the answer stated in the profile? "
            "A plausible but unstated claim is NOT supported."
        ),
        HumanMessage(
            f"CANDIDATE PROFILE:\n{profile}\n\n{_question_text(job, question)}\n\n"
            f"PROPOSED ANSWER:\n{answer}"
        ),
    ]
