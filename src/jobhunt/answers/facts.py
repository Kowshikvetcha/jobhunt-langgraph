"""Your confirmed facts for application forms (data/facts.toml, gitignored).

Rules answer from these and nothing else: no rule ever guesses a fact that is
missing here — the question goes to you instead. Template:
samples/facts.example.toml. Values listed in data/private_values.txt are
masked in traces; these facts never go into an LLM prompt (ADR-022).
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class Identity(BaseModel):
    first_name: str = ""
    last_name: str = ""
    full_name: str = ""
    preferred_name: str = ""
    email: str = ""
    phone: str = ""  # as you type it in forms (national format)
    phone_e164: str = ""
    city: str = ""
    state: str = ""
    country: str = ""
    location: str = ""  # "City, State, Country"
    linkedin: str = ""
    github: str = ""
    website: str = ""


class Work(BaseModel):
    years_experience: str = ""  # total, e.g. "5"
    currently_working: str = ""  # "Yes" / "No"
    current_company: str = ""
    current_title: str = ""
    notice_days: str = ""  # e.g. "30"; 0 = immediately
    # Days from today for a DATE question about availability ("Date Available",
    # interview availability); a start or joining date uses notice_days.
    available_days: str = ""
    # "LWD" / last working day questions: today + this many days, moved back to
    # the Friday before when it lands on a weekend.
    last_working_days: str = ""
    employers: list[str] = Field(default_factory=list)
    us_hours: str = ""  # willing to work US hours: "Yes" / "No"
    # "Are you willing to relocate to <city>?": Yes for these places, No for
    # those; any other place is asked (M7: frequent on Naukri).
    relocate_yes: list[str] = Field(default_factory=list)
    relocate_no: list[str] = Field(default_factory=list)
    # Your certifications, as named on them. "Do you hold an <X> certification?
    # If not, write NA" is answered "NA" only for an X none of these mention.
    certifications: list[str] = Field(default_factory=list)


class Authorization(BaseModel):
    authorized: str = ""  # "Yes" / "No"
    sponsorship: str = ""  # needs sponsorship: "Yes" / "No"


class WorkAuthorization(BaseModel):
    home: Authorization = Authorization()  # your country ([triage.gates] home_names)
    foreign: Authorization = Authorization()  # any other country


class Salary(BaseModel):
    current: str = ""  # as you would write it, e.g. "18,00,000 INR"
    expected_home: str = ""  # expected, in home_currency
    expected_foreign: str = ""  # expected, in foreign_currency
    home_currency: str = ""  # e.g. "INR"
    foreign_currency: str = ""  # e.g. "USD"


class EEO(BaseModel):
    mode: Literal["answer", "decline"] = "decline"
    gender: str = ""
    race: str = ""
    veteran: str = ""
    disability: str = ""
    hispanic: str = ""


class Skills(BaseModel):
    # Years for one skill when it differs from your total ("mlops" = "4").
    years: dict[str, str] = Field(default_factory=dict)
    # A skill NOT on your profile: "" asks you; a number answers with it.
    unlisted_years: str = ""


class Facts(BaseModel):
    identity: Identity = Identity()
    work: Work = Work()
    work_authorization: WorkAuthorization = WorkAuthorization()
    salary: Salary = Salary()
    eeo: EEO = EEO()
    skills: Skills = Skills()


def load_facts(path: Path) -> Facts:
    if not path.exists():
        return Facts()
    with path.open("rb") as fh:
        return Facts(**tomllib.load(fh))
