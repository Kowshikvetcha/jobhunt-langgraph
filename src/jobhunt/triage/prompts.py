"""What the triage LLMs are asked, and the shapes they must answer in.

LEARN: the writer (role "fast") and the judge (role "judge") get the SAME
rubric text. M0 taught us why: a judge grading against a different contract
than the writer was given rejects correct answers (chapter 01, gotchas).

LEARN: the model does not output the verdict or even the score. It extracts
facts — requirements, whether the profile meets each one, dealbreakers — and
code turns those into a score and a verdict (triage/verdict.py). Facts are
easier for a model to get right, and easier for you to audit, than a number.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Literal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

# Bump when the prompts or schemas change: it is part of the LLM cache key, so
# cached answers to the old prompt are not reused.
# v2: silence on a mandatory credential = dealbreaker
# v3: dealbreakers limited to an explicit list (v2 over-applied it to soft skills)
# v4: a profile written in a language shows that language
PROMPT_VERSION = "fit-v4"

RUBRIC = """\
Assess how well a candidate fits a job posting, using ONLY the candidate profile
and the job description given. Never invent facts about either.

Requirements: list the job's requirements (at most 12, most important first).
- importance: "must" if the posting says required / must / minimum / you have;
  "nice" if it says preferred / bonus / plus / nice to have; unclear -> "must".
- met: "yes" only if the profile clearly shows it; "partial" if the profile shows
  something closely related or less of it; "no" if the profile does not show it.
  A profile that is silent on something means "no".
- evidence: the profile fact that shows it, quoted briefly; "" when met is "no".

Dealbreakers: ONLY these kinds of mandatory requirement, when the candidate does
not meet them:
  1. a security clearance;
  2. citizenship, residency or work authorisation for a specific country;
  3. a professional licence or certification the posting says is required;
  4. a degree level the posting requires (e.g. a PhD) that the profile lacks;
  5. a spoken language the posting requires that the profile does not show
     (a profile written in a language shows that language);
  6. at least 3 more years of experience than the profile shows.
People always list credentials like 1-5 when they have them, so a profile that
does not mention a mandatory one means not met. Anything else — a skill, a
domain, a tool, leadership or communication, a type of past role — is NEVER a
dealbreaker: record it as a requirement with met "no" or "partial".
"""


class Requirement(BaseModel):
    text: str = Field(description="The requirement as the posting states it, shortened")
    importance: Literal["must", "nice"]
    met: Literal["yes", "partial", "no"]
    evidence: str = Field(description="Profile fact that shows it, quoted briefly, or ''")


class FitAssessment(BaseModel):
    """A structured fit assessment of one candidate against one job posting."""

    summary: str = Field(description="One sentence: what this job actually is")
    requirements: list[Requirement] = Field(description="At most 12, most important first")
    dealbreakers: list[str] = Field(description="Hard mismatches that make applying pointless")
    rationale: str = Field(description="Two sentences: why this is or is not a good fit")


class JudgeVerdict(BaseModel):
    """A second opinion on a borderline fit assessment."""

    corrections: list[str] = Field(
        description="Specific errors in the assessment (wrong 'met', invented requirement, "
        "false dealbreaker), or [] if it is accurate"
    )
    recommended: Literal["qualified", "skipped", "needs_me"] = Field(
        description="qualified: worth applying; skipped: not worth it; "
        "needs_me: genuinely unclear, a human should decide"
    )
    reason: str = Field(description="One or two sentences explaining the recommendation")


# --------------------------------------------------------------------------
# Job-description trimming
# --------------------------------------------------------------------------
_REQ_HEADING = re.compile(
    r"^[ \t#*\-]*(?:requirements?|qualifications?|minimum qualifications|"
    r"preferred qualifications|what you(?:'ll| will)? (?:need|bring)|"
    r"what we(?:'re| are) looking for|must[- ]haves?|you (?:have|bring|will have)|"
    r"about you|who you are|skills|your profile|your experience)\b.*$",
    re.I | re.M,
)
_HEAD_CHARS = 1500


def trim_jd(jd: str, max_chars: int) -> str:
    """Keep long postings within budget without losing the requirements.

    The opening (what the role is) plus everything from the first requirements
    heading. Most of a long posting is company boilerplate and benefits.
    """
    jd = (jd or "").strip()
    if len(jd) <= max_chars:
        return jd
    m = _REQ_HEADING.search(jd)
    if m and m.start() > _HEAD_CHARS:
        tail = jd[m.start() : m.start() + max_chars - _HEAD_CHARS]
        return jd[:_HEAD_CHARS] + "\n[...]\n" + tail
    return jd[:max_chars]


def jd_hash(jd: str) -> str:
    return hashlib.sha256((jd or "").encode()).hexdigest()[:16]


# --------------------------------------------------------------------------
# Messages
# --------------------------------------------------------------------------
# LEARN: the profile comes FIRST and is identical for every job, so providers
# that cache prompt prefixes (OpenAI does it automatically above ~1,024 tokens)
# bill most of the input at the cached rate after the first call (chapter 06).
def fit_messages(profile: str, job: dict[str, Any], jd: str) -> list[BaseMessage]:
    return [
        SystemMessage(RUBRIC),
        HumanMessage(
            f"CANDIDATE PROFILE:\n{profile}\n\n"
            f"JOB: {job['title']} at {job['company']} ({job['location'] or 'location not given'})"
            f"\n\nJOB DESCRIPTION:\n{jd}"
        ),
    ]


def judge_messages(
    profile: str, job: dict[str, Any], jd: str, assessment: dict[str, Any], score: int
) -> list[BaseMessage]:
    return [
        SystemMessage(
            "You review another model's fit assessment. It was written with these rules:\n\n"
            f"{RUBRIC}\n"
            "Check it against the sources: is each requirement really in the posting? Is each "
            "'met' value supported by the profile? Are the dealbreakers real? Then recommend "
            "qualified, skipped or needs_me. Be strict about evidence, not about wording."
        ),
        HumanMessage(
            f"CANDIDATE PROFILE:\n{profile}\n\n"
            f"JOB: {job['title']} at {job['company']} ({job['location'] or 'location not given'})"
            f"\n\nJOB DESCRIPTION:\n{jd}\n\n"
            f"ASSESSMENT (computed fit score {score}/100):\n"
            f"{json.dumps(assessment, ensure_ascii=False, indent=1)}"
        ),
    ]
