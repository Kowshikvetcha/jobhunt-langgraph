"""triage/rules.py: the deterministic gates (ported from the old jh/rules.py)."""

from __future__ import annotations

import pytest

from jobhunt.core.settings import TriageGates, TriageSettings
from jobhunt.triage.rules import (
    GateConfig,
    classify_work_mode,
    gate,
    gather_evidence,
    required_years,
    score_stack,
    sponsorship_evidence,
)


def config(**gates) -> GateConfig:
    base = dict(
        title_include=["data engineer", "ml engineer"],
        title_exclude=[r"\bintern\b", r"\bsales\b"],
        title_leadership=[r"\b(lead|principal|manager)\b"],
        max_years=5,
        remote_required=True,
        home_names=["india"],
        home_places=["bengaluru", "pune", "delhi", "karnataka"],
        remote_words=["remote", "anywhere"],
        onsite_ok_places=["bengaluru", "pune"],
        foreign_place_patterns=[r"\bmichigan\b", r"\bberlin\b"],
        staffing_patterns=["staffco"],
        services_policy="allow",
        weights={"python": 2.0, "spark": 2.0, "rag": 1.0},
        negative_weights={"java": 3.0},
        min_stack_score=4.0,
    )
    base.update(gates)
    return GateConfig.from_settings(TriageSettings(gates=TriageGates(**base)))


def judge(cfg: GateConfig, title: str, location: str, jd: str, company: str = "Acme"):
    job = {"title": title, "location": location, "jd": jd, "company": company, "source": "x"}
    return gate(job, gather_evidence(job, cfg), cfg)


GOOD_JD = "Fully remote role. Python and Spark pipelines. 3+ years of experience."


# ---------------------------------------------------------------- evidence
@pytest.mark.parametrize(
    ("jd", "location", "mode"),
    [
        ("We are remote-first.", "", "remote"),
        ("Hybrid work model, 3 days a week in the office.", "", "onsite"),
        ("Fully remote. Hybrid work model for some teams.", "", "unknown"),
        ("Build remote sensing models.", "", "unknown"),
        ("This is not a remote role.", "", "onsite"),
        ("Nothing about where.", "Remote - India", "remote"),
        ("Work from the office every day.", "Remote", "unknown"),
    ],
)
def test_classify_work_mode(jd, location, mode):
    assert classify_work_mode(jd, location)[0] == mode


@pytest.mark.parametrize(
    ("jd", "expected"),
    [
        ("3-5 years of experience in data", (3, 5)),
        ("5+ years with Spark", (5, 5)),
        ("at least 4 years experience", (4, 4)),
        ("A company with 12 years of history.", (None, None)),
        ("3 years of ML, 8+ years in data engineering", (8, 8)),
    ],
)
def test_required_years(jd, expected):
    assert required_years(jd)[:2] == expected


def test_stack_score_is_whole_word_and_clamped():
    gates = TriageGates(weights={"rag": 1.0, "java": 1.0}, score_base=3.0)
    assert score_stack("storage and javascript", gates)[0] == 3.0  # no partial-word hits
    score, terms = score_stack("RAG with Java", gates)
    assert score == 5.0 and terms == {"rag": 1.0, "java": 1.0}
    assert score_stack("java", TriageGates(negative_weights={"java": 9}))[0] == 0.0


def test_sponsorship_refusal_wins():
    verdict, refused, offered = sponsorship_evidence(
        "We offer visa sponsorship for senior roles. No visa sponsorship for this position."
    )
    assert verdict == "refused" and len(refused) == 1 and len(offered) == 1
    assert sponsorship_evidence("We do not sponsor visas.")[0] == "refused"
    assert sponsorship_evidence("Hello.")[0] == "silent"


# ---------------------------------------------------------------- the gate
def test_title_gates():
    cfg = config()
    assert judge(cfg, "Sales Executive", "Remote", GOOD_JD).code == "title_not_target"
    assert judge(cfg, "Data Engineer Intern", "Remote", GOOD_JD).code == "title_excluded"
    assert judge(cfg, "Data Engineer", "Remote - India", GOOD_JD).verdict == "pass"


@pytest.mark.parametrize(
    ("location", "jd", "verdict", "code"),
    [
        ("Remote - USA", GOOD_JD, "skip", "remote_foreign"),
        ("Remote - USA", GOOD_JD + " We do not sponsor visas.", "skip", "foreign_no_sponsorship"),
        ("Remote - USA", GOOD_JD + " Visa sponsorship available.", "needs_me",
         "sponsorship_offered_foreign"),
        ("Berlin, Remote", GOOD_JD, "skip", "remote_foreign"),  # foreign city + remote
        ("Pune, Michigan, USA", GOOD_JD, "skip", "foreign_onsite_location"),
        ("Berlin", GOOD_JD, "skip", "foreign_onsite_location"),
        ("Tokyo", GOOD_JD, "skip", "location_ineligible"),
        ("Remote", GOOD_JD + " Candidates must live in the United States.", "needs_me",
         "jd_foreign_only"),
        ("Remote", GOOD_JD + " United States only. We cannot sponsor.", "skip",
         "remote_foreign_jd"),
        ("Remote", GOOD_JD + " Open to candidates in India.", "pass", "pass"),
    ],
)  # fmt: skip
def test_location_and_country_gates(location, jd, verdict, code):
    result = judge(config(), "Data Engineer", location, jd)
    assert (result.verdict, result.code) == (verdict, code)


def test_country_gates_off_without_home():
    cfg = config(home_names=[], home_places=[], foreign_place_patterns=[])
    assert judge(cfg, "Data Engineer", "Berlin", GOOD_JD).verdict == "pass"


def test_onsite_rules():
    cfg = config()
    onsite = "Python, Spark. Work from office 5 days. 3 years of experience."
    assert judge(cfg, "Data Engineer", "Delhi", onsite).code == "onsite_city_out_of_scope"
    ok = judge(cfg, "Data Engineer", "Bengaluru, Karnataka", onsite)
    assert ok.verdict == "pass" and ok.reasons[0].startswith("onsite_local")
    # silent work mode + a home city outside the on-site list: presumed on-site
    silent = "Python and Spark. 3 years of experience."
    assert judge(cfg, "Data Engineer", "Delhi", silent).code == "workmode_presumed_onsite"
    escalate = config(workmode_default="escalate")
    assert judge(escalate, "Data Engineer", "Delhi", silent).code == "workmode_unclear"


def test_years_score_leadership_and_staffing():
    cfg = config()
    assert judge(cfg, "Data Engineer", "Remote", GOOD_JD + " 8+ years").code == "years_exceed"
    weak = "Fully remote. Java services. 3 years of experience."
    assert judge(cfg, "Data Engineer", "Remote", weak).code == "score_below_floor"
    assert judge(cfg, "Lead Data Engineer", "Remote", GOOD_JD).code == "leadership_title"
    allowed = judge(cfg, "Data Engineer", "Remote", GOOD_JD, company="StaffCo Ltd")
    assert allowed.verdict == "pass" and "staffing" in allowed.reasons[0]
    asks = judge(config(services_policy="needs_me"), "Data Engineer", "Remote", GOOD_JD,
                 company="StaffCo Ltd")  # fmt: skip
    assert asks.code == "staffing_employer"


def test_settings_change_changes_version():
    assert config().version == config().version
    assert config().version != config(max_years=6).version
