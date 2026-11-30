"""Naukri inside an application thread (M7, ADR-036): read_form reads the job
page, your approval comes BEFORE the Apply click, the drawer is answered only
from what you approved, rules over your facts and your saved answers, and a
question nothing may answer closes the drawer before its Save, comes back to
you, and needs your approval again.

Real headless Chrome against tests/naukri_site.py; every step opens a new graph
and checkpointer (a new "process"); the real Naukri is never touched.
"""

from __future__ import annotations

import hashlib
from typing import Any

import pytest

from jobhunt.apply import driver
from jobhunt.apply import graph as graph_module
from jobhunt.apply.channels import naukri as naukri_ch
from jobhunt.apply.driver import open_graph, thread_config
from jobhunt.core.jobs import utc_now
from jobhunt.discover.sources import naukri as naukri_site
from tests.browser_fakes import FixtureBrowser, need_chrome  # noqa: F401
from tests.fakes import BagOfWordsEmbeddings
from tests.naukri_site import LOGIN, NaukriSite, job_url

pytestmark = pytest.mark.usefixtures("need_chrome")
PDF = b"%PDF-1.4 the tailored resume"
FACTS = """
[identity]
first_name = "Jane"
last_name = "Example"
email = "jane@example.com"
phone = "98765 43210"

[work]
years_experience = "5"
notice_days = "30"
employers = ["Acme Analytics"]
relocate_yes = ["Pune"]
relocate_no = ["Far City"]

[skills.years]
python = "5"
"""
YEARS = {"q": "How many years of experience do you have in Python?", "type": "text"}
RELOCATE = {"q": "Are you willing to relocate to Pune?", "type": "radio", "options": ["Yes", "No"]}
RESUME = {"q": "Please upload your resume.", "type": "upload"}
CONTRACT = {"q": "Are you comfortable with contract to hire roles?", "type": "chips",
            "options": ["Yes", "No"]}  # fmt: skip


def job_id(n: int) -> str:
    return f"{n:012d}"


@pytest.fixture
def services(home, make_services, monkeypatch):
    (home / "data" / "facts.toml").write_text(FACTS, encoding="utf-8")
    s = make_services(embeddings=BagOfWordsEmbeddings())
    s.settings.answers.llm = False  # a question nothing answers is asked, not proposed
    s.settings.naukri.enabled = True
    s.settings.naukri.drawer_wait_seconds = 4
    s.site = NaukriSite()  # type: ignore[attr-defined]
    s.browser = FixtureBrowser({"www.naukri.com": s.site})  # type: ignore[attr-defined]
    pdf = home / "state" / "artifacts" / "resumes" / "x" / "Jane_Example_Acme.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(PDF)

    async def fake_tailor(state):
        return {"tailored": {"status": "tailored", "pdf": True,
                             "sha256": hashlib.sha256(PDF).hexdigest(),
                             "file": "state/artifacts/resumes/x/Jane_Example_Acme.pdf"},
                "events": [f"{utc_now()} tailor: tailored (test)"]}  # fmt: skip

    monkeypatch.setattr(graph_module, "tailor", fake_tailor)
    monkeypatch.setattr(naukri_site, "SETTLE_MS", 50)
    monkeypatch.setattr(naukri_ch, "UPLOAD_SETTLE_MS", 50)
    return s


def seed(services: Any, n: int, *, state: str = "apply", flow: list | None = None) -> str:
    jid = job_id(n)
    url = services.site.add(jid, state=state, flow=flow)
    services.jobs.upsert_postings(
        [{"id": f"naukri:{jid}", "source": "naukri", "external_id": jid, "title": "Data Engineer",
          "company": f"Acme {n}", "location": "Pune", "url": url, "jd": "Python, Spark.",
          "ats": "naukri", "board_token": None, "ats_job_id": jid}], "d1",
    )  # fmt: skip
    fit = {"summary": "fit", "dealbreakers": [], "rationale": "ok", "requirements": []}
    services.triage.save([{"job_id": f"naukri:{jid}", "run_id": "t1", "rules_version": "v",
                           "stage": "llm", "verdict": "qualified", "reason_code": "llm_fit",
                           "reasons": [], "fit_score": 80, "fit": fit}])  # fmt: skip
    return f"naukri:{jid}"


async def start(services: Any, jid: str, mode: str = "live") -> tuple[dict, dict]:
    async with open_graph(services) as graph:
        app = await driver.start(services, graph, jid, mode)
        payload = await driver.waiting_payload(graph, app) if app["stage"] == "waiting" else {}
    return app, payload


async def approve(services: Any, app: dict, submit: bool = True) -> dict:
    async with open_graph(services) as graph:
        return await driver.decide(services, graph, app["id"], "approve", allow_submit=submit)


async def state_of(services: Any, app: dict) -> dict:
    async with open_graph(services) as graph:
        return (await graph.aget_state(thread_config(app))).values


def live(services: Any) -> None:
    services.settings.submit.enabled = True


# --------------------------------------------------------------------------
async def test_a_dry_run_reads_the_job_page_and_never_clicks_apply(services):
    jid = seed(services, 1, flow=[YEARS])
    app, payload = await start(services, jid, "dry_run")

    assert app["waiting_kind"] == "approve", app.get("last_error")
    p = payload["packet"]
    assert p["channel"] == "naukri"
    assert p["form"]["status"] == "ready" and "only after Apply" in p["form"]["reason"]
    assert p["form"]["screenshot"].endswith("job.png")
    assert p["answers"]["source"] == "Naukri's drawer (questions met after Apply)"
    assert services.browser.calls == [{"attach": True}]  # your logged-in Chrome, nothing else
    done = await approve(services, app, submit=False)
    assert (done["stage"], done["outcome"]) == ("done", "approved_dry_run")
    assert services.site.applied == {} and services.attempts.listing() == []


async def test_a_one_click_job_is_applied_by_the_apply_click_recorded_first(services):
    live(services)
    jid = seed(services, 2)  # no questions: Apply applies
    app, _ = await start(services, jid)
    done = await approve(services, app)

    assert (done["stage"], done["outcome"]) == ("done", "submitted"), done.get("last_error")
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "confirmed" and attempt["clicked_at"]
    assert attempt["confirmation_text"] == 'Applied to "Data Engineer"'
    assert list(services.site.applied) == [job_id(2)]
    assert services.browser.submits == [0, 1]  # read the page; then ONE application


async def test_drawer_questions_are_answered_from_rules_and_the_resume_uploaded(services):
    live(services)
    jid = seed(services, 3, flow=[YEARS, RELOCATE, RESUME])
    app, _ = await start(services, jid)
    done = await approve(services, app)

    state = await state_of(services, app)
    assert (done["stage"], done["outcome"]) == ("done", "submitted"), state["outcome"]
    got = {a["q"]: a["a"] for a in services.site.applied[job_id(3)]}
    assert got == {YEARS["q"]: "5", RELOCATE["q"]: "Yes", RESUME["q"]: "Jane_Example_Acme.pdf"}
    steps = state["outcome"]["drawer"]["steps"]
    sources = [s["source"] for s in steps]
    assert sources == ["facts:skills.years.python", "facts:work.relocate_yes", "tailored résumé"]


async def test_an_unknown_question_closes_the_drawer_comes_to_you_and_back(services):
    live(services)
    jid = seed(services, 4, flow=[YEARS, CONTRACT])
    app, _ = await start(services, jid)
    app = await approve(services, app)

    # 1. Nothing may answer "contract to hire": the drawer was closed BEFORE
    #    its Save, the page offers Apply again, and the attempt says not sent.
    assert app["waiting_kind"] == "questions", app.get("last_error")
    assert services.site.applied == {}
    [first] = services.attempts.listing()
    assert first["status"] == "not_sent" and "offers Apply again" in first["detail"]
    async with open_graph(services) as graph:
        payload = await driver.waiting_payload(graph, app)
        [q] = payload["questions"]
        assert (q["label"], q["options"]) == (CONTRACT["q"], ["Yes", "No"])
        # 2. You answer it; the thread comes back for your approval of a NEW packet.
        app = await driver.answer_questions(services, graph, app["id"], {q["id"]: "Yes"})
        payload = await driver.waiting_payload(graph, app)
    assert app["waiting_kind"] == "approve"
    items = {i["label"]: (i["answer"], i["source"]) for i in payload["packet"]["answers"]["items"]}
    assert items == {CONTRACT["q"]: ("Yes", "you")}

    # 3. Approved again: Apply, the rule answers the first question, your
    #    approved answer the second; the application goes through.
    done = await approve(services, app)
    assert (done["stage"], done["outcome"]) == ("done", "submitted"), done.get("last_error")
    got = {a["q"]: a["a"] for a in services.site.applied[job_id(4)]}
    assert got == {YEARS["q"]: "5", CONTRACT["q"]: "Yes"}
    assert [a["status"] for a in services.attempts.listing()] == ["confirmed", "not_sent"]
    state = await state_of(services, app)
    assert state["outcome"]["drawer"]["steps"][1]["source"] == "you approved it"


async def test_an_optional_question_nothing_answers_is_skipped(services):
    live(services)
    optional = {"q": "Anything else you would like to share?", "type": "text", "optional": True}
    jid = seed(services, 5, flow=[optional, YEARS])
    app, _ = await start(services, jid)
    done = await approve(services, app)

    assert done["outcome"] == "submitted", done.get("last_error")
    got = {a["q"]: a["a"] for a in services.site.applied[job_id(5)]}
    assert got == {optional["q"]: None, YEARS["q"]: "5"}


async def test_an_answer_that_does_not_land_sends_nothing(services):
    live(services)
    # the box keeps 3 characters: the rule's "30 days" arrives as "30"
    jid = seed(services, 6, flow=[{"q": "What is your notice period?", "type": "text",
                                   "maxlength": 3}])  # fmt: skip
    app, _ = await start(services, jid)
    done = await approve(services, app)

    state = await state_of(services, app)
    assert (done["stage"], done["outcome"]) == ("done", "refused"), state["outcome"]
    assert "did not land" in state["outcome"]["reason"]
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "not_sent" and services.site.applied == {}


@pytest.mark.parametrize(
    ("state", "why"),
    [("company_site", "company's own site"), ("applied", "already shows this job as applied")],
)
async def test_jobs_the_apply_button_cannot_take_are_handed_to_you(services, state, why):
    jid = seed(services, 7, state=state)
    app, payload = await start(services, jid)

    assert app["waiting_kind"] == "handoff"
    assert why in payload["reason"]
    assert services.site.applied == {}


async def test_an_expired_posting_ends_the_thread(services):
    jid = seed(services, 8, state="expired")
    app, _ = await start(services, jid)
    assert (app["stage"], app["outcome"]) == ("done", "posting_closed")


async def test_a_login_wall_before_the_click_sends_nothing(services):
    live(services)
    jid = seed(services, 9)
    app, _ = await start(services, jid)
    real = services.site.job_html
    services.site.job_html = lambda _id: LOGIN  # logged out since the approval
    done = await approve(services, app)
    services.site.job_html = real

    state = await state_of(services, app)
    assert done["outcome"] == "refused" and "log in to Naukri" in state["outcome"]["reason"]
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "not_sent" and not attempt["clicked_at"]


async def test_naukri_switched_off_hands_its_jobs_to_you(services):
    services.settings.naukri.enabled = False
    jid = seed(services, 10)
    app, payload = await start(services, jid)
    assert app["waiting_kind"] == "handoff" and "switched off" in payload["reason"]
    assert services.browser.calls == []


def test_the_page_url_carries_the_job_id():
    assert naukri_site.job_id_from_url(job_url(job_id(11))) == job_id(11)
