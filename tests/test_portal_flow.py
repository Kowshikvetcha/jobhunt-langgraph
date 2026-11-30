"""Other ATS forms inside an application thread (M6c): read_form -> answers -> fill_form
-> approve -> (live) submit, the form agent, and the hand-off to you.

Real headless Chrome against local pages; every step opens a new graph and
checkpointer (a new "process"); the network is never touched.
"""

from __future__ import annotations

import hashlib
from typing import Any

import pytest

from jobhunt.apply import driver
from jobhunt.apply import graph as graph_module
from jobhunt.apply.channels import portal
from jobhunt.apply.driver import NotWaiting, open_graph, thread_config
from jobhunt.core.jobs import utc_now
from tests.browser_fakes import FIXTURES, FixtureBrowser
from tests.fakes import BagOfWordsEmbeddings, form_reader
from tests.test_submit_flow import FakeGmail

pytestmark = pytest.mark.usefixtures("need_chrome")
LEVER = "lever:acme:abc-123"
SR = "smartrecruiters:acme:123"
WORKDAY = "workday:acme:R-77"
PDF = b"%PDF-1.4 the tailored resume"
FACTS = """
[identity]
first_name = "Jane"
last_name = "Example"
full_name = "Jane Example"
email = "jane@example.com"
phone = "98765 43210"
phone_e164 = "+91 98765 43210"
country = "India"
location = "Example City, Example State, Example Land"
linkedin = "https://linkedin.com/in/jane"

[work]
notice_days = "30"
us_hours = "Yes"

[eeo]
mode = "decline"
"""
JOBS = {
    LEVER: ("lever", "https://jobs.lever.co/acme/abc-123", "acme", "abc-123"),
    SR: ("smartrecruiters", "https://jobs.smartrecruiters.com/acme/123", "acme", "123"),
    WORKDAY: ("workday", "https://acme.wd5.myworkdayjobs.com/careers/job/R-77", None, None),
}


def page(name: str, extra: str = "", submit_mode: str = "") -> str:
    html = (FIXTURES / name).read_text(encoding="utf-8")
    if submit_mode:
        extra += f"<script>window.SUBMIT_MODE = {submit_mode!r};</script>"
    return html.replace("<!-- EXTRA -->", extra)


@pytest.fixture
def services(home, make_services, monkeypatch):
    (home / "data" / "facts.toml").write_text(FACTS, encoding="utf-8")
    s = make_services(embeddings=BagOfWordsEmbeddings(), fast=form_reader())
    s.settings.answers.llm = False  # unanswered questions are asked, not proposed
    s.browser = FixtureBrowser(
        {
            "jobs.lever.co": page("portal_form.html"),
            "jobs.smartrecruiters.com": page("portal_hidden.html"),
        }
    )
    for job_id, (ats, url, token, ats_id) in JOBS.items():
        s.jobs.upsert_postings(
            [{"id": job_id, "source": ats, "external_id": ats_id or "R-77",
              "title": "Data Engineer", "company": "Acme", "location": "Remote", "url": url,
              "jd": "Python.", "ats": ats, "board_token": token, "ats_job_id": ats_id}], "d1",
        )  # fmt: skip
        fit = {"summary": "fit", "dealbreakers": [], "rationale": "ok", "requirements": []}
        s.triage.save([{"job_id": job_id, "run_id": "t1", "rules_version": "v", "stage": "llm",
                        "verdict": "qualified", "reason_code": "llm_fit", "reasons": [],
                        "fit_score": 80, "fit": fit}])  # fmt: skip
    pdf = home / "state" / "artifacts" / "resumes" / "x" / "Jane_Example_Acme.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(PDF)

    async def fake_tailor(state):
        return {"tailored": {"status": "tailored", "pdf": True,
                             "sha256": hashlib.sha256(PDF).hexdigest(),
                             "file": "state/artifacts/resumes/x/Jane_Example_Acme.pdf"},
                "events": [f"{utc_now()} tailor: tailored (test)"]}  # fmt: skip

    monkeypatch.setattr(graph_module, "tailor", fake_tailor)
    monkeypatch.setattr(portal, "UPLOAD_SETTLE_MS", 0)
    return s


async def to_approval(services: Any, job_id: str, mode: str = "dry_run") -> tuple[dict, dict]:
    """Start the thread; answer any questions it asks ("No" to sponsorship)."""
    async with open_graph(services) as graph:
        app = await driver.start(services, graph, job_id, mode)
        if app["waiting_kind"] == "questions":
            payload = await driver.waiting_payload(graph, app)
            given = {q["id"]: "No" for q in payload["questions"]}
            app = await driver.answer_questions(services, graph, app["id"], given)
        payload = await driver.waiting_payload(graph, app)
    return app, payload


async def state_of(services: Any, app: dict) -> dict:
    async with open_graph(services) as graph:
        return (await graph.aget_state(thread_config(app))).values


# --------------------------------------------------------------------------
async def test_a_lever_form_is_read_from_the_page_answered_and_filled(services):
    app, payload = await to_approval(services, LEVER)

    assert app["waiting_kind"] == "approve", app.get("last_error")
    p = payload["packet"]
    assert p["channel"] == "lever"
    assert p["answers"]["source"] == "the form on the page"
    form = p["form"]
    assert form["status"] == "filled", form.get("problems")
    assert form["read_by"] == "the page" and len(form["fields"]) >= 10
    by_label = {f["label"]: f for f in form["fields"]}
    assert by_label["Phone"]["got"] == "+91 98765 43210"
    assert by_label["How did you hear about us?"]["got"] == "Company website"
    assert by_label["Resume/CV"]["got"] == "Jane_Example_Acme.pdf"
    assert services.browser.submits == [0, 0]  # read, then fill: never submitted

    async with open_graph(services) as graph:
        done = await driver.decide(services, graph, app["id"], "approve")
    assert (done["stage"], done["outcome"]) == ("done", "approved_dry_run")


async def test_a_live_portal_application_is_sent_once_and_confirmed(services):
    services.browser.routes["jobs.lever.co"] = page("portal_form.html", submit_mode="confirm")
    services.settings.submit.enabled = True
    services.settings.submit.confirm_timeout_seconds = 3
    services.gmail = FakeGmail()
    app, _ = await to_approval(services, LEVER, "live")

    async with open_graph(services) as graph:
        done = await driver.decide(services, graph, app["id"], "approve", allow_submit=True)
    state = await state_of(services, app)
    assert (done["stage"], done["outcome"]) == ("done", "submitted"), state.get("outcome")
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "confirmed" and attempt["clicked_at"]
    assert services.browser.submits == [0, 0, 1]  # read, fill, submit ONCE


async def test_the_form_agent_reads_a_form_the_page_does_not_label(services):
    app, payload = await to_approval(services, SR)
    state = await state_of(services, app)

    assert app["waiting_kind"] == "approve", app.get("last_error")
    assert any("read_form: read by the form agent" in e for e in state["events"])
    assert state["reading"]["reveal"] == "I'm interested"
    form = payload["packet"]["form"]
    assert form["status"] == "filled" and form["read_by"] == "the form agent"
    got = {f["label"]: f["got"] for f in form["fields"]}
    assert got == {"What is your notice period?": "30 days", "Email address": "jane@example.com"}


async def test_a_workday_job_waits_for_you_to_apply_by_hand(services):
    app, payload = await to_approval(services, WORKDAY)

    assert app["waiting_kind"] == "handoff"
    assert payload["resume"]["file"].endswith("Jane_Example_Acme.pdf")
    assert services.browser.pages == []  # no browser for a site with no filler
    async with open_graph(services) as graph:
        with pytest.raises(NotWaiting, match="jobhunt done"):
            await driver.decide(services, graph, app["id"], "approve")
        done = await driver.answer_handoff(services, graph, app["id"], "applied", "via their site")
    assert (done["stage"], done["outcome"]) == ("done", "applied_by_you")
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "confirmed"
    assert attempt["detail"] == "applied by hand: via their site"
    # the same role at the same company, under any job id, is never applied to again
    assert services.attempts.already_applied("other:id", "Acme Inc", "Data Engineer") is not None


async def test_skipping_a_handed_off_job_records_nothing_as_sent(services):
    app, _ = await to_approval(services, WORKDAY)
    async with open_graph(services) as graph:
        done = await driver.answer_handoff(services, graph, app["id"], "skipped")
    assert (done["stage"], done["outcome"]) == ("rejected", "skipped_by_you")
    assert services.attempts.listing() == []


async def test_a_form_that_needs_an_account_is_handed_to_you(services):
    login = '<label for="pw">Password</label><input id="pw" type="password">'
    services.browser.routes["jobs.lever.co"] = page("portal_form.html", extra=login)
    app, payload = await to_approval(services, LEVER)

    assert app["waiting_kind"] == "handoff"
    assert "password" in payload["reason"]
    state = await state_of(services, app)
    assert state["channel"] == "handoff" and state["reading"]["status"] == "handoff"
