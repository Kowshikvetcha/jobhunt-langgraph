"""The browser-free parts of M6a: the fill plan, matching rules, form parsing,
the browser lock and snapshots."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from jobhunt.answers.questions import parse_greenhouse
from jobhunt.answers.resolvers import RESUME
from jobhunt.apply.channels.greenhouse import (
    form_url,
    on_greenhouse,
    phone_matches,
    place_score,
    text_matches,
    value_matches,
)
from jobhunt.apply.form import calling_code, form_plan, packet_form
from jobhunt.core.browser import BrowserBusy, BrowserProvider, FileLock, prune_snapshots
from jobhunt.core.settings import BrowserSettings


def item(id_: str, kind: str, answer, status: str = "ok", section: str = "custom",
         required: bool = True) -> dict:  # fmt: skip
    return {"id": id_, "label": id_.title(), "kind": kind, "answer": answer, "status": status,
            "section": section, "required": required, "options": [], "source": "", "detail": "",
            "order": 0}  # fmt: skip


def test_form_plan_from_answers(tmp_path: Path):
    answers = {"items": [
        item("first_name", "text", "Jane"),
        item("phone", "text", "555 0100"),
        item("location", "location", "Pune, Maharashtra, India"),
        item("resume", "file", RESUME),
        item("cover_letter", "file", RESUME, required=False),
        item("question_1", "select", "No"),
        item("question_2", "multiselect", ["A", "B"], required=False),
        item("question_3", "text", None, status="skip", required=False),
        item("gender", "select", "Decline To Self Identify", section="eeo", required=False),
        item("race", "select", "Asian", section="eeo", required=True),
    ]}  # fmt: skip
    plan = form_plan(answers, tmp_path / "Jane_Example_Acme.pdf")
    kinds = {p["id"]: p["kind"] for p in plan}
    assert kinds == {"first_name": "text", "phone": "phone", "location": "location",
                     "resume": "file", "question_1": "select", "question_2": "multiselect",
                     "gender": "select", "race": "select"}  # fmt: skip
    assert next(p for p in plan if p["id"] == "resume")["value"].endswith("Jane_Example_Acme.pdf")
    voluntary = {p["id"] for p in plan if p["voluntary"]}
    assert voluntary == {"gender"}  # a REQUIRED self-identification question is checked fully
    assert form_plan(answers, None) and all(p["kind"] != "file" for p in form_plan(answers, None))


def test_the_resume_goes_to_the_real_resume_field_not_an_autofill_box(tmp_path: Path):
    # The live Ashby form: an optional "Autofill from resume" box above the
    # required "Resume" field. The first file field used to win.
    autofill = {
        **item("label:autofill", "file", RESUME, required=False),
        "label": "Autofill from resume Upload your resume here to autofill key fields",
    }
    resume = {**item("id:_systemfield_resume", "file", RESUME), "label": "Resume"}
    cover = {**item("id:cover", "file", RESUME, required=False), "label": "Cover letter"}
    answers = {"from_page": True, "items": [autofill, item("name", "text", "Jane"), cover, resume]}
    files = [p for p in form_plan(answers, tmp_path / "cv.pdf") if p["kind"] == "file"]
    assert [p["id"] for p in files] == ["id:_systemfield_resume"]
    # only an autofill box: no upload at all (it is not the application's résumé)
    assert not [p for p in form_plan({"from_page": True, "items": [autofill]}, tmp_path / "cv.pdf")]
    # an optional plain "CV" field loses to a required "Attach your resume"
    cv = {**item("cv", "file", RESUME, required=False), "label": "CV"}
    attach = {**item("attach", "file", RESUME), "label": "Attach your resume"}
    plan = form_plan({"from_page": True, "items": [cv, attach]}, tmp_path / "cv.pdf")
    assert [p["id"] for p in plan] == ["attach"]


def test_an_autofill_box_is_not_answered_with_the_resume():
    from jobhunt.answers.resolvers import resolve

    q = {
        "id": "label:autofill",
        "label": "Autofill from resume Upload your resume here",
        "kind": "file",
        "required": False,
        "options": [],
        "section": "custom",
    }
    assert resolve(q, None, {}, None, "") is None  # facts/cfg unused for files
    assert resolve({**q, "id": "id:resume", "label": "Resume"}, None, {}, None, "") is not None


def test_calling_code_from_facts():
    assert calling_code("98765 43210", "+91 98765 43210") == "91"
    assert calling_code("098765 43210", "+919876543210") == "91"  # trunk zero
    assert calling_code("555 0100", "+15550100") == "1"
    assert calling_code("555 0100", "") == "" and calling_code("", "+91") == ""


def test_matching_rules():
    assert value_matches("India", "india") and not value_matches("", "India")
    assert value_matches("+91", "India", calling_code="91")
    assert not value_matches("+1", "India", calling_code="91")
    assert not value_matches("+91", "India")  # no calling code known: no alias
    assert not value_matches("Indiana", "India")
    assert phone_matches("+91 098765 43210", "98765 43210") and not phone_matches(
        "123", "98765 43210"
    )
    assert text_matches("a  b\r\nc", "a b c") and not text_matches("30 day", "30 days")


def test_place_score_picks_the_city_not_a_lookalike():
    want = "Pune, Maharashtra, India"
    assert place_score("Pune, Maharashtra, India", want) == 2
    assert place_score("Pune, India", want) == 1
    assert place_score("Pune", want) == 0
    assert place_score("Pune Cantonment, Maharashtra, India", want) is None
    assert place_score("New Pune, India", want) is None
    assert place_score("anything", "") is None


def test_greenhouse_urls():
    assert (
        form_url("acme", "12") == "https://job-boards.greenhouse.io/embed/job_app?for=acme&token=12"
    )
    assert on_greenhouse("https://job-boards.greenhouse.io/x") and on_greenhouse(
        "https://greenhouse.io"
    )
    assert not on_greenhouse("https://greenhouse.io.evil.example/") and not on_greenhouse("")


def test_packet_form_keeps_what_you_approve():
    form = {"status": "filled", "url": "u", "screenshot": "s.png", "final_url": "u2",
            "fields": [{"id": "a", "label": "A", "wanted": "x", "got": "x", "ok": True,
                        "note": ""}], "problems": [], "warnings": [], "unfilled": [],
            "page_errors": []}  # fmt: skip
    assert packet_form(form) == {"status": "filled", "url": "u", "screenshot": "s.png",
                                 "fields": [{"label": "A", "wanted": "x", "got": "x", "ok": True}],
                                 "problems": [], "warnings": []}  # fmt: skip
    assert packet_form({"status": "not_supported", "reason": "r"}) == {
        "status": "not_supported", "reason": "r"}  # fmt: skip


def test_parse_greenhouse_location_and_compliance():
    data = {
        "questions": [{"label": "First Name", "required": True,
                       "fields": [{"name": "first_name", "type": "input_text"}]}],
        "location_questions": [
            {"label": "Longitude", "required": True,
             "fields": [{"name": "longitude", "type": "input_hidden"}]},
            {"label": "Location", "required": True,
             "fields": [{"name": "location", "type": "input_text"}]},
        ],
        "compliance": [{"type": "eeoc", "questions": [
            {"label": "Gender", "required": False, "fields": [
                {"name": "gender", "type": "multi_value_single_select",
                 "values": [{"label": "Male"}, {"label": "Decline To Self Identify"}]}]}]}],
    }  # fmt: skip
    qs = {q["id"]: q for q in parse_greenhouse(data)}
    assert set(qs) == {"first_name", "location", "gender"}
    assert qs["location"]["kind"] == "location" and qs["location"]["required"]
    assert qs["gender"]["section"] == "eeo" and qs["gender"]["options"][-1].startswith("Decline")


# --------------------------------------------------------------------------
# the lock and snapshots
# --------------------------------------------------------------------------
def test_file_lock_is_exclusive(tmp_path: Path):
    a, b = FileLock(tmp_path / "browser.lock"), FileLock(tmp_path / "browser.lock")
    assert a.try_acquire()
    assert not b.try_acquire()  # a second holder is refused
    a.release()
    assert b.try_acquire()
    b.release()


async def test_a_busy_browser_waits_then_gives_up(tmp_path: Path):
    holder = FileLock(tmp_path / "browser.lock")
    assert holder.try_acquire()
    provider = BrowserProvider(BrowserSettings(lock_timeout_seconds=0.6), tmp_path / "browser.lock")
    with pytest.raises(BrowserBusy):
        async with provider.page():
            pass  # never reached: the lock is held by someone else
    holder.release()


def test_old_snapshots_are_pruned(tmp_path: Path):
    for name in ("2026-11-01", "2026-11-29", "not-a-date"):
        (tmp_path / name).mkdir()
    assert prune_snapshots(tmp_path, keep_days=14, today=dt.date(2026, 11, 30)) == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-11-29", "not-a-date"]


async def test_attach_starts_your_chrome_when_its_port_is_closed(monkeypatch):
    import os
    import socket

    from jobhunt.core import browser
    from jobhunt.core.browser import ensure_chrome

    # The port stays bound by this socket for the whole test. An earlier version freed
    # it and had a second Python process bind it again: while that process started,
    # Windows could hand the free port to any other outgoing connection, the stand-in's
    # bind failed silently and the test timed out under load. Bound but not listening,
    # the port refuses connections, exactly like a Chrome that is not running.
    with socket.socket() as chrome:
        chrome.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{chrome.getsockname()[1]}"
        assert await ensure_chrome(url, [], 1) == (
            False, "the automation Chrome is not running ([runner] chrome_command is empty)"
        )  # fmt: skip

        started = []

        def fake_chrome(cmd, **kwargs):  # "Chrome" starts and opens its debugging port
            started.append((cmd, kwargs.get("creationflags")))
            chrome.listen()

        monkeypatch.setattr(browser.subprocess, "Popen", fake_chrome)
        cmd = ["chrome.exe", "--remote-debugging-port=9222", "--user-data-dir=profile"]
        assert await ensure_chrome(url, cmd, 20) == (True, "")
        sp, detached = browser.subprocess, 0
        if os.name == "nt":  # it must outlive jobhunt: its own detached process group
            detached = sp.DETACHED_PROCESS | sp.CREATE_NEW_PROCESS_GROUP
        assert started == [(cmd, detached)]
