"""answers/resolvers.py: rules over confirmed facts, and the strict option matcher."""

from __future__ import annotations

import pytest

from jobhunt.answers.facts import Facts
from jobhunt.answers.nodes import _finalize
from jobhunt.answers.resolvers import (
    CONSENT,
    DECLINE,
    RESUME,
    Ask,
    Resolved,
    match_option,
    other_option,
    resolve,
)
from jobhunt.core.settings import TriageGates, TriageSettings
from jobhunt.triage.rules import GateConfig

CFG = GateConfig.from_settings(
    TriageSettings(gates=TriageGates(home_names=["india"], home_places=["bengaluru", "pune"]))
)
FACTS = Facts(
    identity={"first_name": "Jane", "last_name": "Example", "email": "jane@example.com",
              "phone": "555 0100", "city": "Pune", "linkedin": "https://linkedin.com/in/jane"},
    work={"years_experience": "5", "currently_working": "Yes", "current_company": "Example Co",
          "notice_days": "30"},
    work_authorization={"home": {"authorized": "Yes", "sponsorship": "No"},
                        "foreign": {"authorized": "No", "sponsorship": "Yes"}},
    salary={"current": "18,00,000 INR", "expected_home": "25,00,000 INR",
            "expected_foreign": "", "home_currency": "INR", "foreign_currency": "USD"},
    eeo={"mode": "decline"},
    skills={"years": {"mlops": "4"}, "unlisted_years": ""},
)  # fmt: skip
PROFILE = "Python, PySpark, Databricks, MLflow, Airflow, SQL. 5 years."
JOB_HOME = {"location": "Pune, India", "source": "greenhouse"}
JOB_US = {"location": "Remote - USA", "source": "lever"}


def q(label: str, kind: str = "text", options: list[str] | None = None, **kw) -> dict:
    return {"id": "x", "label": label, "required": True, "kind": kind, "options": options or [],
            "section": kw.pop("section", "custom"), **kw}  # fmt: skip


def answer(label: str, job: dict = JOB_HOME, **kw):
    return resolve(q(label, **kw), FACTS, job, CFG, PROFILE)


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("First Name", "Jane"),
        ("Last Name", "Example"),
        ("Email", "jane@example.com"),
        ("Phone", "555 0100"),
        ("LinkedIn Profile Link", "https://linkedin.com/in/jane"),
        ("What is your current location?", "Pune"),
        ("What is current/ last payroll company name?", "Example Co"),
        ("Are you currently working?", "Yes"),
        ("How did you hear about this job?", "Company website"),
        ("What is your official notice period?", "30 days"),
        ("How soon you can join us?", "Within 30 days"),
        ("Can you join in 15-20 days?", "No"),
        ("Can you join within 45 days?", "Yes"),
    ],
)
def test_facts_answer_plain_questions(label, expected):
    got = answer(label)
    assert isinstance(got, Resolved) and got.answer == expected


def test_legal_questions_are_jurisdiction_aware():
    assert answer("Are you legally authorized to work in India?").answer == "Yes"
    assert answer("Will you require visa sponsorship?").answer == "No"  # job is in India
    assert answer("Will you require visa sponsorship?", job=JOB_US).answer == "Yes"
    assert answer("Are you authorized to work in the United States?").answer == "No"
    unknown = answer("Will you require sponsorship?", job={"location": "Remote"})
    assert isinstance(unknown, Ask) and unknown.sensitive
    assert isinstance(answer("Have you ever been convicted of a crime?"), Ask)


def test_salary_reads_exactly_one_fact():
    assert answer("What is your Current CTC (Fixed and Var)?").answer == "18,00,000 INR"
    assert answer("What is your Expected CTC in terms of INR?").answer == "25,00,000 INR"
    assert isinstance(answer("Expected salary in USD?"), Ask)  # no foreign figure
    assert isinstance(answer("Current salary in EUR?"), Ask)  # currency mismatch
    assert isinstance(answer("What salary do you want?"), Ask)  # current or expected?


def test_a_minimum_salary_to_consider_is_the_expected_one():
    want = "25,00,000 INR"
    label = "What is your minimum required yearly salary to consider this position?"
    assert answer(label).answer == want
    assert answer("What is the minimum salary you would accept?").answer == want
    assert answer("Current CTC (required)").answer == "18,00,000 INR"  # "required" alone: current


@pytest.mark.parametrize(
    "label", ["Legal Name (First and Last)", "Full legal name", "Name (First and Last)"]
)
def test_a_legal_name_is_your_full_name(label):
    got = answer(label)  # no full_name in FACTS: first and last
    assert isinstance(got, Resolved) and got.answer == "Jane Example"


def test_legal_first_and_last_names_stay_separate():
    assert answer("Legal First Name").answer == "Jane"
    assert answer("Legal Last Name").answer == "Example"


def test_other_option_only_for_a_value_no_option_names():
    assert other_option(["Bengaluru", "Other"], "Kochi, Kerala, India") == "Other"
    assert other_option(["Bengaluru", "Other"], "Bangalore, Karnataka, India") is None  # same city
    assert other_option(["Kochi (Infopark)", "Other"], "Kochi") is None  # near miss
    assert other_option(["Yes", "Other"], "No") is None
    assert other_option(["0-5", "Others"], "7") is None
    assert other_option(["Bengaluru", "Pune"], "Kochi") is None  # no "Other" offered
    assert other_option(["Bengaluru", "Other city", "Others"], "Kochi") is None  # which one?


def test_other_is_taken_for_plain_facts_never_for_salary_or_a_model():
    loc = q("Current Location", kind="select", options=["Bengaluru", "Other"])
    item = _finalize(loc, 0, "Kochi, Kerala, India", "facts:identity.location")
    assert item["status"] == "ok" and item["answer"] == "Other"
    pay = q("Expected CTC?", kind="select", options=["10-15 LPA", "Other"])
    assert _finalize(pay, 0, "42,00,000 INR", "facts:salary.expected_home")["status"] == "ask"
    assert _finalize(loc, 0, "Kochi", "llm")["status"] == "ask"


def test_years_and_skills():
    assert answer("How many years of experience do you have in overall?").answer == "5"
    assert answer("How many years of experience do you have with Databricks?").answer == "5"
    assert answer("How many years of experience in MLOps?").answer == "4"  # override
    assert answer("Do you have 3+ years of Python experience?").answer == "Yes"
    assert answer("Do you have 7+ years of Python experience?").answer == "No"
    k8s = answer("How many years of experience do you have with Kubernetes?")
    assert isinstance(k8s, Ask) and "not on your profile" in k8s.why
    assert answer("Do you have experience in Python?").answer == "Yes"
    assert answer("Do you have experience in Rust?") is None  # unknown: bank or LLM may try


NAUKRI = Facts(
    work={"years_experience": "5", "employers": ["Example Co"], "current_company": "Example Co",
          "relocate_yes": ["Pune", "Bengaluru"], "relocate_no": ["Far City"],
          "certifications": ["Example Cloud Data Engineer Associate"]},
)  # fmt: skip


def naukri(label: str, facts: Facts = NAUKRI):
    return resolve(q(label), facts, {"location": "Pune", "source": "naukri"}, CFG, PROFILE)


def test_questions_seen_on_naukri():
    # M7: ported from the old jh/naukri.py rules, with the real questions it met
    assert naukri("Total IT Experience?").answer == "5"
    assert naukri("Overall experience").answer == "5"
    assert naukri("How many years of experience do you have in databrikcs?").answer == "5"
    assert naukri("Do you have experience as data engineer") is None  # not on the profile
    assert naukri("Are you ready to relocate to bengaluru?").answer == "Yes"
    assert naukri("Are you willing to relocate to Far City?").answer == "No"
    elsewhere = naukri("Are you willing to relocate to Kolkata?")
    assert isinstance(elsewhere, Ask) and not elsewhere.sensitive
    # the place first (the live Ashby form at CUBE)
    assert naukri("If not in Bengaluru, are you ready to relocate?").answer == "Yes"
    far = naukri("If you are not based in Far City, would you be willing to relocate?")
    assert far.answer == "No"
    assert isinstance(naukri("If not in Kolkata, are you ready to relocate?"), Ask)
    assert naukri("Are you ex-TCS employee? if not write NA").answer == "NA"
    assert naukri("Are you an ex-Infosys employee?").answer == "No"
    assert isinstance(naukri("Are you an ex Example employee?"), Ask)  # you were: details
    assert naukri("Do you hold any AWS certification? If not, write NA").answer == "NA"
    assert isinstance(naukri("Do you hold any Cloud certification? If not, write NA"), Ask)
    assert naukri("How did you hear about this job?").answer == "Naukri"


def test_typos_are_read_narrowly():
    from jobhunt.answers.resolvers import skill_known, typo_of

    known = {"databricks", "airflow", "pyspark"}
    assert typo_of("databrikcs", known) == "databricks"  # a swapped pair is one edit
    assert typo_of("airflwo", known) == "airflow"
    assert typo_of("spark", known) is None  # too short to call a typo
    assert typo_of("kubernetes", known) is None  # a real technology, not a misspelling
    assert skill_known("databrikcs", PROFILE) and not skill_known("snowflake", PROFILE)


def test_eeo_consent_files():
    gender = q("Gender", "select", ["Male", "Female", "Decline to self-identify"], section="eeo")
    assert resolve(gender, FACTS, JOB_HOME, CFG, PROFILE).answer == DECLINE
    assert answer("Capco Job Candidate Privacy Notice Acknowledgement").answer == CONSENT
    assert answer("Resume/CV", kind="file").answer == RESUME
    assert answer("Cover Letter", kind="file") is None


def test_no_rule_returns_none_and_missing_facts_ask():
    assert answer("What is your preferred location?") is None
    empty = resolve(q("Email"), Facts(), JOB_HOME, CFG, PROFILE)
    assert isinstance(empty, Ask) and not empty.sensitive


@pytest.mark.parametrize(
    ("options", "want", "expected"),
    [
        (["Yes", "No"], "yes", "Yes"),
        (["Yes - I will need sponsorship now", "No"], "No", "No"),  # never a substring
        (["No, I do not need sponsorship", "Yes"], "No", "No, I do not need sponsorship"),
        (["0-2 Years", "2-4 Years", "4-6 Years", "6+ Years"], "5", "4-6 Years"),
        (["0-2", "3-5", "5+"], "5", "5+"),  # "5+" normalises to "5": exact wins
        # a shared boundary: years you HAVE take the range starting there,
        # days you WAIT take the range ending there (real Greenhouse options)
        (["0-5 years", "5-10 years"], "5", "5-10 years"),
        (["0-3yrs", "3-5yrs", "5-7yrs", "13yrs+"], "5", "5-7yrs"),
        (["0-1yr", "1-2yrs", "3-4yrs", "4yrs+"], "5", "4yrs+"),
        (["10-13yrs", "13yrs+"], "13", "13yrs+"),
        (
            ["Immediate", "15 Days - 30 days", "30 Days - 45 days", "90days+"],
            "Within 30 days",
            "15 Days - 30 days",
        ),  # fmt: skip
        (["60 days - 90 days", "90days+"], "90 days", "60 days - 90 days"),
        (["0-5", "3-8"], "4", None),  # an overlap that is not a boundary: ambiguous
        (["Immediate", "15 days", "30 days", "60 days"], "Within 30 days", "30 days"),
        (["Immediate joiner", "30 days"], "Immediately", "Immediate joiner"),
        (["Male", "Female", "I don't wish to answer"], DECLINE, "I don't wish to answer"),
        (["Acknowledged"], CONSENT, "Acknowledged"),
        (["I agree", "I do not agree"], CONSENT, "I agree"),
        (["India (+91)", "United States (+1)"], "India", "India (+91)"),
        (["Pune", "Mumbai"], "Delhi", None),
        (["Bengaluru", "Other"], "Bangalore, Karnataka, India", "Bengaluru"),  # one city
        # salaries in LPA: rupees converted; open bounds one way take the tightest
        (
            [
                "less than 8 LPA",
                "more than 8 LPA",
                "less than 15 LPA",
                "more than 15 LPA",
                "Less or equal to 26 LPA",
                "More than 26 LPA",
            ],
            "42,00,000 INR",
            "More than 26 LPA",
        ),  # fmt: skip
        (["0-10 LPA", "10-20 LPA", "20-25 LPA", "25+ LPA"], "2200000", "20-25 LPA"),
        (["0-10 LPA", "10-20 LPA", "20 LPA+"], "25 LPA", "20 LPA+"),
        (["0-10 LPA", "10-20 LPA"], "USD 150000", None),  # another currency: asked
        (["0-10 LPA", "10-20 LPA"], "50000", None),  # neither rupees a year nor lakhs
        (["1+ years", "3+ years", "5+ years"], "6", "5+ years"),
        (["less than 30 days", "less than 60 days"], "15 days", "less than 30 days"),
        (["more than 8", "less than 15"], "10", None),  # bounds both ways: asked
    ],
)
def test_match_option(options, want, expected):
    assert match_option(options, want) == expected
