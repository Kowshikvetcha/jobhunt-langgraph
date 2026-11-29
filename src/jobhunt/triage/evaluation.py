"""A small labelled evaluation of the LLM stage (samples/triage_eval.jsonl).

Ten fictional postings, each labelled against the fictional person in
samples/profile.example.md: "qualified", "skipped", or "either" (genuinely
borderline: any verdict is acceptable). It runs the SAME prompt, schema,
score and thresholds as the triage graph, so after changing a prompt, a model
role or a threshold you can see whether decisions got better or worse.

    uv run jobhunt eval-triage        (about $0.02 with the default models)

M10 turns this into a LangSmith dataset with evaluators; this is the
smallest useful version of the same idea.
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


async def evaluate(services: Any, cases: list[dict[str, Any]], profile: str) -> list[EvalRow]:
    llm = services.settings.triage.llm
    rows = []
    for case in cases:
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
        rows.append(EvalRow(case["id"], case["title"], case["label"], outcome, score, judged))
    return rows
