"""The evaluation harness (M10, ADR-041), offline: LangSmith's aevaluate with
upload off, over the real case files, with fake models whose answers are
known, so every metric can be checked exactly.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from jobhunt.answers.prompts import AnswerCheck, Proposal
from jobhunt.evals import harness, suites
from jobhunt.triage.prompts import FitAssessment, JudgeVerdict
from tests.fakes import mail_reader, routed_model, structured


def fit(*met: str):
    reqs = [{"text": f"req {i}", "importance": "must", "met": m, "evidence": ""}
            for i, m in enumerate(met)]  # fmt: skip
    return structured(FitAssessment, summary="A role.", requirements=reqs, dealbreakers=[],
                      rationale="Because.")  # fmt: skip


GOOD, BAD, HALF = fit("yes", "yes", "yes"), fit("no", "no", "no"), fit("yes", "no", "partial")
FIT_ROUTES = {  # by "at <company> (": e07 is WRONG on purpose (labelled skipped)
    " at Northwind (": GOOD, " at Contoso (": GOOD, " at Fabrikam (": BAD, " at Tailspin (": BAD,
    " at Adatum (": BAD, " at Litware (": GOOD, " at Proseware (": GOOD, " at Woodgrove (": HALF,
    " at Margie (": BAD, " at Lucerne (": GOOD,
}  # fmt: skip


def proposal(answer: str, confidence: str = "high"):
    return structured(Proposal, answer=answer, confidence=confidence, evidence="the profile")


# Keyed by the start of the QUESTION line ("QUESTION (select): ..."): the
# profile in the same prompt mentions Airflow, Delta Lake and AWS too.
ANSWERS = {
    "Do you have hands-on": proposal("Yes"), "Have you used Delta": proposal("Yes"),
    "Do you have professional experience with Scala": proposal("No"),
    "Do you have experience with Java": proposal("No"), "Which cloud": proposal("AWS"),
    "Highest level": proposal("Bachelor's degree"), "Do you hold an AWS": proposal("Yes"),
    "Have you built a retrieval": proposal("Yes"), "Which workflow": proposal("Apache Airflow"),
    "Do you have experience with Kubernetes": proposal("No"),  # the judge refuses it below
    "Are you willing to work night": proposal("", "low"),
    "Have you managed a team": proposal("No"),  # the judge lets it through: a FALSE answer
}  # fmt: skip
ANSWER_ROUTES = {f"): {k}": v for k, v in ANSWERS.items()}
JUDGE_ROUTES = {f"): {k}": structured(AnswerCheck, supported="Kubernetes" not in k,
                                      reason="checked") for k in ANSWERS}  # fmt: skip


@pytest.fixture
def services(home, make_services):
    s = make_services(
        fast=routed_model({**FIT_ROUTES, **ANSWER_ROUTES}),
        judge=routed_model({" at Woodgrove (": structured(JudgeVerdict, corrections=[],
                                                          recommended="qualified", reason="ok"),
                            **JUDGE_ROUTES}),
    )  # fmt: skip
    return s


# --------------------------------------------------------------------------
async def test_fit_suite_scores_every_case_and_saves_the_run(services):
    report = await harness.run_suite(services, "fit")

    assert len(report["rows"]) == 10 and report["mode"] == "local"
    by = {r["case"]: r for r in report["rows"]}
    assert by["e07"]["scores"]["verdict_ok"] is False  # the planted mistake
    assert by["e08"]["outputs"]["judged"] is True and by["e08"]["scores"]["verdict_ok"] is True
    assert report["summary"]["accuracy"]["score"] == pytest.approx(7 / 8)  # "either" not counted
    assert report["summary"]["accuracy"]["comment"] == "7/8 labelled cases"
    saved = json.loads(await asyncio.to_thread(Path(report["path"]).read_text, encoding="utf-8"))
    assert saved["meta"]["prompt"] and saved["meta"]["models"]["fast"]


async def test_answers_suite_counts_false_answers_apart(services):
    report = await harness.run_suite(services, "answers")
    s = report["summary"]
    by = {r["case"]: r for r in report["rows"]}
    assert by["a10"]["outputs"]["answer"] is None  # the judge refused "No" for Kubernetes
    assert by["a09"]["scores"]["answer_correct"] is True  # "Apache Airflow" contains "Airflow"
    assert by["a12"]["scores"]["false_answer"] is True  # answered where it should have asked
    assert s["accuracy"]["score"] == pytest.approx(11 / 12)
    assert s["false_answer_rate"]["score"] == pytest.approx(1 / 12)
    assert s["asked_share"]["score"] == pytest.approx(2 / 12)


async def test_mail_suite_sorts_in_batches_and_compares_runs(services):
    services.models._cache["fast"] = mail_reader()  # noqa: SLF001
    first = await harness.run_suite(services, "mail", batch_size=6)
    assert len(first["rows"]) == 14 and first["meta"]["batch_size"] == 6
    assert first["summary"]["unchecked_share"]["score"] == 0
    assert "per category:" in first["summary"]["accuracy"]["comment"]
    assert first["flipped"] == []  # nothing to compare with yet

    services.models._cache["fast"] = mail_reader("always_invent")  # noqa: SLF001
    second = await harness.run_suite(services, "mail", batch_size=6)
    # every batch's first answer now fails its quote check, even asked alone
    assert second["summary"]["unchecked_share"]["score"] > 0
    flipped = {f["case"] for f in second["flipped"]}
    assert flipped and all(f["now"] < f["before"] for f in second["flipped"])


async def test_a_local_run_never_reaches_the_network(services, monkeypatch):
    import requests

    calls: list[str] = []

    def refuse(self, method, url, *a, **kw):  # LangSmith's client sends with requests
        calls.append(url)
        raise AssertionError(f"a local eval run tried to reach {url}")

    monkeypatch.setattr(requests.sessions.Session, "request", refuse)
    report = await harness.run_suite(services, "fit")
    assert report["mode"] == "local" and calls == []


async def test_repetitions_run_each_case_again(services):
    report = await harness.run_suite(services, "fit", repetitions=2)
    assert len(report["rows"]) == 20


async def test_langsmith_needs_a_key(services, monkeypatch):
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    with pytest.raises(harness.EvalSetupError, match="LANGSMITH_API_KEY"):
        await harness.run_suite(services, "fit", langsmith=True)
    with pytest.raises(harness.EvalSetupError, match="unknown suite"):
        await harness.run_suite(services, "nope")


class FakeClient:
    def __init__(self, cases: list[str] | None = None) -> None:
        self.cases, self.created = cases, []

    def has_dataset(self, dataset_name: str) -> bool:
        return self.cases is not None

    def read_dataset(self, dataset_name: str) -> Any:
        return type("D", (), {"id": "ds"})()

    def create_dataset(self, name: str, description: str) -> Any:
        self.created.append(("dataset", name))
        return type("D", (), {"id": "ds"})()

    def list_examples(self, dataset_id: str) -> list[Any]:
        return [type("E", (), {"metadata": {"case": c}})() for c in self.cases or []]

    def create_examples(self, **kw: Any) -> None:
        self.created.append(("examples", [m["case"] for m in kw["metadata"]]))


def test_a_dataset_is_created_once_and_only_new_cases_added(home):
    suite = suites.SUITES["answers"]
    cases = harness.load_cases(home / "samples", suite)
    fresh = FakeClient()
    harness.sync_dataset(fresh, "jobhunt-answers", suite, cases)
    assert fresh.created[0] == ("dataset", "jobhunt-answers") and len(fresh.created[1][1]) == 12
    known = FakeClient([c["id"] for c in cases[:10]])
    harness.sync_dataset(known, "jobhunt-answers", suite, cases)
    assert known.created == [("examples", ["a11", "a12"])]


def test_evaluators():
    assert suites.verdict_ok({"verdict": "skipped"}, {"label": "either"})
    assert not suites.answer_correct({"answer": "No"}, {"expect": None})
    assert suites.false_answer({"answer": "No"}, {"expect": None})
    assert not suites.false_answer({"answer": None}, {"expect": "Yes"})  # asked: not false
    assert suites.answer_correct({"answer": "Bachelor’s degree"}, {"expect": "Bachelor's degree"})
    ref = {"expect": {"category": "rejection", "company": "Contoso Ltd", "role": ""}}
    assert suites.company_ok({"company": "Contoso"}, ref) and suites.category_ok(
        {"category": "rejection"}, ref
    )
    assert not suites.company_ok(
        {"company": "Contoso"}, {"expect": {**ref["expect"], "company": ""}}
    )


async def test_each_mail_repetition_sorts_again(services):
    model = services.models._cache["fast"] = mail_reader()  # noqa: SLF001
    report = await harness.run_suite(services, "mail", batch_size=14, repetitions=2)
    assert len(report["rows"]) == 28
    assert len(model.prompts) == 2  # one call of 14 per repetition, not one reused answer
