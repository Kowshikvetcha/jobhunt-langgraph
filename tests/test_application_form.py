"""fill_form inside an application thread: questions -> your answers -> the real
browser code fills the (local) Greenhouse form -> the packet shows what it holds.

Every step opens a new graph and checkpointer (a new "process"). The browser is
a FixtureBrowser (real headless Chrome, local HTML); the network is fake.
"""

from __future__ import annotations

import pytest

from jobhunt.apply import driver
from jobhunt.apply import graph as graph_module
from jobhunt.apply.channels import greenhouse
from jobhunt.apply.driver import open_graph, thread_config
from jobhunt.core.jobs import utc_now
from tests.browser_fakes import FixtureBrowser, form_html
from tests.fakes import BagOfWordsEmbeddings
from tests.http_fakes import Routes, fake_http

pytestmark = pytest.mark.usefixtures("need_chrome")
JOB = "greenhouse:acme:123"
API = "https://boards-api.greenhouse.io/v1/boards/acme/jobs/123?questions=true"
FACTS = """
[identity]
first_name = "Jane"
last_name = "Example"
email = "jane@example.com"
phone = "98765 43210"
phone_e164 = "+91 98765 43210"
country = "India"
location = "Example City, Example State, Example Land"

[eeo]
mode = "decline"
"""


def q(name: str, label: str, type_: str = "input_text", required: bool = True,
      values: list[str] | None = None) -> dict:  # fmt: skip
    choices = [{"label": v, "value": i} for i, v in enumerate(values or [])]
    return {"label": label, "required": required,
            "fields": [{"name": name, "type": type_, "values": choices}]}  # fmt: skip


FORM = {
    "questions": [
        q("first_name", "First Name"), q("last_name", "Last Name"), q("email", "Email"),
        q("phone", "Phone"), q("resume", "Resume/CV", "input_file"),
        q("question_1", "Do you need visa sponsorship?", "multi_value_single_select",
          values=["Yes", "No"]),
        q("question_2", "What is your notice period?"),
        q("question_3", "Why do you want to join us?", "textarea"),
        q("question_4", "Pronouns", "multi_value_multi_select", required=False,
          values=["He/Him", "She/Her", "They/Them", "I prefer not to say"]),
    ],
    "location_questions": [{"label": "Location", "required": True,
                            "fields": [{"name": "location", "type": "input_text"}]}],
    "compliance": [{"type": "eeoc", "questions": [{"label": "Gender", "required": False, "fields": [
        {"name": "gender", "type": "multi_value_single_select",
         "values": [{"label": "Male"}, {"label": "Female"},
                    {"label": "Decline To Self Identify"}]}]}]}],
}  # fmt: skip


@pytest.fixture
def services(home, make_services, monkeypatch):
    (home / "data" / "facts.toml").write_text(FACTS, encoding="utf-8")
    s = make_services(embeddings=BagOfWordsEmbeddings())
    s.settings.answers.llm = False  # unanswered questions are asked, not proposed
    s.browser = FixtureBrowser({"job-boards.greenhouse.io": form_html()})
    s.jobs.upsert_postings(
        [{"id": JOB, "source": "greenhouse", "external_id": "123", "title": "Data Engineer",
          "company": "Acme", "location": "Remote", "url": "https://boards.greenhouse.io/acme/jobs/123",
          "jd": "Python.", "ats": "greenhouse", "board_token": "acme", "ats_job_id": "123"}],
        "d1",
    )  # fmt: skip
    s.triage.save([{"job_id": JOB, "run_id": "t1", "rules_version": "v", "stage": "llm",
                    "verdict": "qualified", "reason_code": "llm_fit", "reasons": [],
                    "fit_score": 80, "fit": {"summary": "fit", "dealbreakers": [],
                                             "rationale": "ok", "requirements": []}}])  # fmt: skip
    # The résumé branch is M5's business: a tailored PDF on disk is all fill_form needs.
    pdf = home / "state" / "artifacts" / "resumes" / "x" / "Jane_Example_Acme.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"%PDF-1.4 test")

    async def fake_tailor(state):
        return {"tailored": {"status": "tailored", "pdf": True, "sha256": "0" * 64,
                             "file": "state/artifacts/resumes/x/Jane_Example_Acme.pdf"},
                "events": [f"{utc_now()} tailor: tailored (test)"]}  # fmt: skip

    monkeypatch.setattr(graph_module, "tailor", fake_tailor)
    monkeypatch.setattr(greenhouse, "UPLOAD_SETTLE_MS", 0)
    return s


async def test_answers_then_a_filled_form_in_the_packet(home, services):
    routes = Routes({API: FORM})
    async with open_graph(services) as graph, fake_http(routes) as http:
        app = await driver.start(services, graph, JOB, http=http)
    assert app["waiting_kind"] == "questions"
    async with open_graph(services) as graph, fake_http(routes) as http:
        payload = await driver.waiting_payload(graph, app)
        asked = {x["id"] for x in payload["questions"]}
        assert asked == {"question_1", "question_2", "question_3"}
        app = await driver.answer_questions(
            services, graph, app["id"],
            {"question_1": "No", "question_2": "30 days", "question_3": "The data platform."},
            http=http,
        )  # fmt: skip
    assert app["waiting_kind"] == "approve", app.get("last_error")

    async with open_graph(services) as graph:
        payload = await driver.waiting_payload(graph, app)
    form = payload["packet"]["form"]
    assert form["status"] == "filled", form.get("problems")
    held = {x["label"]: (x["got"], x["ok"]) for x in form["fields"]}
    assert held["Location"] == ("Example City, Example State, Example Land", True)
    assert held["Phone"] == ("+91 98765 43210", True)
    assert held["Resume/CV"] == ("Jane_Example_Acme.pdf", True)
    assert held["Do you need visa sponsorship?"] == ("No", True)
    assert held["Gender"] == ("Decline To Self Identify", True)  # declined, voluntary
    assert "Pronouns" not in held  # optional and unanswered: left blank
    assert (home / form["screenshot"]).exists() and form["screenshot"].startswith("state/")

    async with open_graph(services) as graph:
        done = await driver.decide(services, graph, app["id"], "approve")
        state = (await graph.aget_state(thread_config(app))).values
    assert done["outcome"] == "approved_dry_run"
    assert services.browser.submitted == [False]  # filled, read back, never submitted
    assert any(e.split(" ", 1)[1].startswith("form: filled") for e in state["events"])


async def test_no_pdf_means_no_browser(services, monkeypatch):
    async def no_pdf(state):
        return {"tailored": {"status": "baseline", "pdf": False, "pdf_error": "no Chrome"},
                "events": [f"{utc_now()} tailor: baseline (test)"]}  # fmt: skip

    monkeypatch.setattr(graph_module, "tailor", no_pdf)
    services.settings.answers.llm = False
    routes = Routes({API: {"questions": FORM["questions"][:4]}})  # nothing left to ask
    async with open_graph(services) as graph, fake_http(routes) as http:
        app = await driver.start(services, graph, JOB, http=http)
        payload = await driver.waiting_payload(graph, app)
    form = payload["packet"]["form"]
    assert form == {"status": "blocked", "reason": "no résumé PDF to upload (no Chrome)"}
    assert services.browser.pages == []  # no browser was opened
