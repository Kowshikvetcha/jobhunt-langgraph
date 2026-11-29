"""From an LLM assessment to a verdict: plain code, no model (ADR-014).

fit score = 100 x (0.8 x must-have coverage + 0.2 x nice-to-have coverage)
            where yes = 1, partial = 0.5, no = 0; capped at 25 with a dealbreaker

score >= qualify_at  -> qualified
score <  skip_below  -> skipped
otherwise            -> borderline: the judge decides (or you, if the judge is off)
"""

from __future__ import annotations

from typing import Any, Literal

from jobhunt.core.settings import TriageLLM

MET_VALUE = {"yes": 1.0, "partial": 0.5, "no": 0.0}
DEALBREAKER_CAP = 25


def fit_score(assessment: dict[str, Any]) -> int:
    reqs = assessment.get("requirements") or []

    def coverage(kind: str) -> float | None:
        values = [MET_VALUE[r["met"]] for r in reqs if r["importance"] == kind]
        return sum(values) / len(values) if values else None

    must = coverage("must")
    nice = coverage("nice")
    if must is None and nice is None:
        score = 50.0  # nothing to measure: let the judge look at it
    else:
        must = must if must is not None else nice
        nice = nice if nice is not None else must
        score = 100 * (0.8 * must + 0.2 * nice)
    if assessment.get("dealbreakers"):
        score = min(score, DEALBREAKER_CAP)
    return round(score)


Outcome = Literal["qualified", "skipped", "borderline"]


def llm_outcome(score: int, assessment: dict[str, Any], llm: TriageLLM) -> tuple[Outcome, str]:
    if assessment.get("dealbreakers"):
        return "skipped", "llm_dealbreaker"
    if score >= llm.qualify_at:
        return "qualified", "llm_fit"
    if score < llm.skip_below:
        return "skipped", "llm_low_fit"
    return "borderline", "llm_borderline"
