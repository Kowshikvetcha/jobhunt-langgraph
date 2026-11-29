"""Fit score, verdict thresholds, JD trimming and profile masking."""

from __future__ import annotations

import pytest

from jobhunt.core.settings import TriageLLM, load_settings
from jobhunt.triage.profile import ProfileMissing, load_fit_profile
from jobhunt.triage.prompts import trim_jd
from jobhunt.triage.verdict import fit_score, llm_outcome


def req(importance: str, met: str) -> dict:
    return {"text": "x", "importance": importance, "met": met, "evidence": ""}


def assessment(*reqs: dict, dealbreakers: list[str] | None = None) -> dict:
    return {"summary": "", "requirements": list(reqs), "dealbreakers": dealbreakers or [],
            "rationale": ""}  # fmt: skip


@pytest.mark.parametrize(
    ("reqs", "expected"),
    [
        ([req("must", "yes"), req("must", "yes"), req("nice", "no")], 80),
        ([req("must", "yes"), req("must", "partial"), req("nice", "yes")], 80),
        ([req("must", "no"), req("must", "yes")], 50),  # no nice-to-haves: must counts for both
        ([req("nice", "yes")], 100),
        ([], 50),  # nothing to measure: borderline on purpose
    ],
)
def test_fit_score(reqs, expected):
    assert fit_score(assessment(*reqs)) == expected


def test_dealbreaker_caps_score_and_skips():
    a = assessment(req("must", "yes"), dealbreakers=["requires security clearance"])
    assert fit_score(a) == 25
    assert llm_outcome(90, a, TriageLLM()) == ("skipped", "llm_dealbreaker")


@pytest.mark.parametrize(
    ("score", "outcome"),
    [(70, "qualified"), (69, "borderline"), (45, "borderline"), (44, "skipped")],
)
def test_thresholds(score, outcome):
    assert llm_outcome(score, assessment(), TriageLLM(qualify_at=70, skip_below=45))[0] == outcome


def test_skip_below_must_not_exceed_qualify_at():
    with pytest.raises(ValueError, match="skip_below"):
        TriageLLM(qualify_at=40, skip_below=60)


def test_trim_jd_keeps_opening_and_requirements():
    jd = "Role intro. " * 200 + "\nBenefits and perks. " * 300 + "\nRequirements:\n- Python\n- SQL"
    trimmed = trim_jd(jd, 2500)
    assert trimmed.startswith("Role intro.") and len(trimmed) <= 2510
    jd2 = "Role intro. " * 200 + "\nRequirements:\n- Python\n- SQL\n" + "Benefits. " * 500
    assert "Requirements:\n- Python" in trim_jd(jd2, 2500)
    assert trim_jd("short", 100) == "short"


def test_profile_is_masked_before_any_llm(home):
    settings = load_settings(home)
    with pytest.raises(ProfileMissing):
        load_fit_profile(settings)
    (home / "data" / "profile.md").write_text(
        "<!-- instructions -->\n# Profile\nJane Q. Example, jane@example.com, +1 555 0100\n"
        "## Skills\nPython, Spark\n",
        encoding="utf-8",
    )
    (home / "data" / "private_values.txt").write_text(
        "Jane Q. Example\n+1 555 0100\n", encoding="utf-8"
    )
    profile = load_fit_profile(settings)
    assert "Jane" not in profile.text and "555" not in profile.text
    assert "jane@example.com" not in profile.text and "instructions" not in profile.text
    assert "Python, Spark" in profile.text and len(profile.hash) == 16
