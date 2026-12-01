"""A small labelled evaluation of the LLM stage (samples/triage_eval.jsonl).

Ten fictional postings, each labelled against the fictional person in
samples/profile.example.md: "qualified", "skipped", or "either" (genuinely
borderline: any verdict is acceptable). It runs the SAME prompt, schema,
score and thresholds as the triage graph, so after changing a prompt, a model
role or a threshold you can see whether decisions got better or worse.

    uv run jobhunt eval-triage        (about $0.02 with the default models)

M10 runs it through the evaluation harness (jobhunt/evals: `jobhunt eval
fit`, LangSmith's evaluator API, results kept and compared); `assess_case`
below is that suite's target.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jobhunt.triage.prompts import (
    FitAssessment,
    JudgeVerdict,
    fit_messages,
    judge_messages,
    trim_jd,
)
from jobhunt.triage.verdict import fit_score, llm_outcome


@dataclass
class EvalRow:
    id: str
    title: str
    label: str
    verdict: str
    score: int
    judged: bool

    @property
    def correct(self) -> bool:
        return self.label == "either" or self.label == self.verdict


def load_cases(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def sample_profile(path: Path) -> str:
    return re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S).strip()


async def assess_case(services: Any, profile: str, case: dict[str, Any]) -> dict[str, Any]:
    """One posting through the triage LLM stage, as the graph does it:
    {"verdict", "score", "judged"}."""
    llm = services.settings.triage.llm
    jd = trim_jd(case["jd"], llm.max_jd_chars)
    async with services.budget.atrack("fast"):
        model = (await services.models.achat("fast")).with_structured_output(FitAssessment)
        assessment = (await model.ainvoke(fit_messages(profile, case, jd))).model_dump()
    score = fit_score(assessment)
    outcome, _ = llm_outcome(score, assessment, llm)
    judged = False
    if outcome == "borderline":
        judged = True
        async with services.budget.atrack("judge"):
            model = (await services.models.achat("judge")).with_structured_output(JudgeVerdict)
            outcome = (
                await model.ainvoke(judge_messages(profile, case, jd, assessment, score))
            ).recommended
    return {"verdict": outcome, "score": score, "judged": judged}


async def evaluate(services: Any, cases: list[dict[str, Any]], profile: str) -> list[EvalRow]:
    rows = []
    for case in cases:
        r = await assess_case(services, profile, case)
        rows.append(EvalRow(case["id"], case["title"], case["label"], r["verdict"], r["score"],
                            r["judged"]))  # fmt: skip
    return rows
