"""Dates in answers (answers/dates.py): absolute or relative to the day the form
is filled, never guessed; the availability rule; date answers checked."""

from __future__ import annotations

import datetime as dt

import pytest

from jobhunt.answers.dates import add_months, format_date, last_weekday, to_date
from jobhunt.answers.facts import Facts
from jobhunt.answers.nodes import _finalize, _validate
from jobhunt.answers.resolvers import Ask, Resolved, resolve
from jobhunt.core.settings import TriageSettings
from jobhunt.triage.rules import GateConfig

MON = dt.date(2026, 12, 7)  # a Monday


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("today", MON),
        ("Immediately", MON),
        ("tomorrow", dt.date(2026, 12, 8)),
        ("in 7 days", dt.date(2026, 12, 14)),
        ("next week", dt.date(2026, 12, 14)),
        ("the next week of the current date", dt.date(2026, 12, 14)),  # a real answer
        ("two weeks from now", dt.date(2026, 12, 21)),
        ("within 15 days", dt.date(2026, 12, 22)),
        ("in 1 month", dt.date(2027, 1, 7)),
        ("2026-12-24", dt.date(2026, 12, 24)),
        ("24 Dec 2026", dt.date(2026, 12, 24)),
        ("December 24, 2026", dt.date(2026, 12, 24)),
        ("24/12/2026", dt.date(2026, 12, 24)),  # only one reading is a date
        ("12/24/2026", dt.date(2026, 12, 24)),
        ("08/12/2026", None),  # August or December: asked, never guessed
        ("2026-02-30", None),
        ("soon", None),
        ("", None),
    ],
)
def test_to_date(text, expected):
    assert to_date(text, MON) == expected


def test_months_keep_the_day_or_end_the_month():
    assert add_months(dt.date(2027, 1, 31), 1) == dt.date(2027, 2, 28)
    assert add_months(dt.date(2026, 12, 15), 1) == dt.date(2027, 1, 15)


@pytest.mark.parametrize(
    ("fmt", "expected"),
    [("MM/DD/YYYY", "12/14/2026"), ("dd-mm-yyyy", "14-12-2026"), ("YYYY-MM-DD", "2026-12-14"),
     ("", "2026-12-14"), ("DD.MM.YY", "14.12.26")],
)  # fmt: skip
def test_format_date_follows_the_placeholder(fmt, expected):
    assert format_date(dt.date(2026, 12, 14), fmt) == expected


CFG = GateConfig.from_settings(TriageSettings())
JOB = {"location": "Pune, India", "source": "workable"}


def q(label: str, kind: str = "date") -> dict:
    return {"id": "x", "label": label, "required": True, "kind": kind, "options": [],
            "section": "custom"}  # fmt: skip


def test_an_availability_date_comes_from_the_notice_period():
    facts = Facts(work={"notice_days": "30"})
    for label in ("Date Available", "Earliest start date", "When can you start?"):
        got = resolve(q(label), facts, JOB, CFG, "")
        assert isinstance(got, Resolved) and got.answer == "in 30 days", label


def test_available_days_answers_availability_but_never_a_start_date():
    facts = Facts(work={"notice_days": "30", "available_days": "7"})
    for label in ("Date Available", "Interview availability", "Available from"):
        got = resolve(q(label), facts, JOB, CFG, "")
        assert got.answer == "in 7 days" and got.source == "facts:work.available_days", label
    for label in ("Earliest start date", "Joining date", "When can you join?"):
        assert resolve(q(label), facts, JOB, CFG, "").answer == "in 30 days", label


def test_an_availability_date_needs_a_notice_period_and_is_an_availability():
    facts = Facts(work={"notice_days": "30"})
    now = resolve(q("Date Available"), Facts(work={"notice_days": "0"}), JOB, CFG, "")
    assert now.answer == "today"
    assert isinstance(resolve(q("Date Available"), Facts(), JOB, CFG, ""), Ask)
    assert resolve(q("Date of birth"), facts, JOB, CFG, "") is None  # not the notice period
    # the same words in a TEXT question keep the old answer ("Within 30 days")
    assert resolve(q("Start date", kind="text"), facts, JOB, CFG, "").answer == "Within 30 days"


def test_a_date_question_takes_only_a_date():
    item = {**q("Date Available"), "status": "ask"}
    clean, errors = _validate([item], {"x": "the next week of the current date"})
    assert clean == {"x": "the next week of the current date"} and not errors
    clean, errors = _validate([item], {"x": "whenever"})
    assert not clean and "is not a date" in errors[0]
    assert _finalize(q("Date Available"), 0, "asap-ish", "llm")["status"] == "ask"
    ok = _finalize(q("Date Available"), 0, "in 30 days", "facts:work.notice_days")
    assert ok["status"] == "ok"


def test_a_weekday_date_moves_back_to_friday():
    tue = dt.date(2026, 12, 1)
    assert to_date("in 60 days, a weekday", tue) == dt.date(2027, 1, 29)  # Sat 30 -> Fri 29
    assert to_date("in 60 days", tue) == dt.date(2027, 1, 30)
    assert to_date("in 4 days, a working day", tue) == dt.date(2026, 12, 4)  # Sat 5 -> Fri 4
    assert last_weekday(dt.date(2027, 1, 31)) == dt.date(2027, 1, 29)  # Sunday
    assert last_weekday(dt.date(2027, 1, 27)) == dt.date(2027, 1, 27)  # a Wednesday stays


def test_lwd_comes_from_last_working_days_dated_today_in_a_text_field():
    facts = Facts(work={"last_working_days": "60"})
    want = to_date("in 60 days, a weekday", dt.date.today()).strftime("%d %b %Y")
    labels = ("Please mention your LWD", "Last working day", "Last day at your current company")
    for label in labels:
        got = resolve(q(label, kind="text"), facts, JOB, CFG, "")
        assert got.answer == want and got.source == "facts:work.last_working_days", label
    dated = resolve(q("LWD", kind="date"), facts, JOB, CFG, "")
    assert dated.answer == "in 60 days, a weekday"  # a date field: dated when filled
    assert resolve(q("Please mention your LWD", kind="text"), Facts(), JOB, CFG, "") is None
