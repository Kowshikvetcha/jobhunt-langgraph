"""The web console (M9, ADR-040), through FastAPI's test client: pages, every
decision, the safety checks, queued decisions, and the tracker over SSE.

Threads are real (checkpointer + store on the test home); jobs are on Lever
(no browser here: the form is "unavailable", so the thread reaches approval)
and Workday (a hand-off). Nothing touches the network.
"""

from __future__ import annotations

import asyncio
import hashlib
from typing import Any

import pytest
from fastapi.testclient import TestClient

from jobhunt.apply import driver
from jobhunt.apply import graph as graph_module
from jobhunt.core.jobs import utc_now
from jobhunt.web.app import artifact_url, create_app
from tests.fakes import BagOfWordsEmbeddings
from tests.http_fakes import Routes, fake_http

PDF = b"%PDF-1.4 a resume"
FACTS = """
[identity]
first_name = "Jane"
last_name = "Example"
full_name = "Jane Example"
email = "jane@example.com"
phone = "555 0100"
"""
JOBS = {
    "lever:acme:1": ("lever", "<script>alert(1)</script> Data Engineer", "Acme One"),
    "lever:acme:2": ("lever", "ML Engineer", "Acme Two"),
    "workday:acme:3": ("workday", "Analyst", "Acme Three"),
}


@pytest.fixture
def setup(home, make_services, monkeypatch):
    (home / "data" / "facts.toml").write_text(FACTS, encoding="utf-8")
    s = make_services(embeddings=BagOfWordsEmbeddings())
    s.settings.answers.llm = False
    for job_id, (ats, title, company) in JOBS.items():
        posting = {"id": job_id, "source": ats, "external_id": job_id, "ats": ats,
                   "title": title, "company": company, "url": "https://acme.example.com/j",
                   "board_token": "acme", "ats_job_id": job_id[-1]}  # fmt: skip
        s.jobs.upsert_postings([posting], "d1")
        fit = {"summary": "fit", "dealbreakers": [], "rationale": "ok", "requirements": []}
        s.triage.save([{"job_id": job_id, "run_id": "t1", "rules_version": "v", "stage": "llm",
                        "verdict": "qualified", "reason_code": "llm_fit", "reasons": [],
                        "fit_score": 80, "fit": fit}])  # fmt: skip
    pdf = home / "state" / "artifacts" / "resumes" / "x" / "r.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(PDF)

    async def fake_tailor(state):
        t = {"status": "tailored", "pdf": True, "file": "state/artifacts/resumes/x/r.pdf",
             "sha256": hashlib.sha256(PDF).hexdigest(), "pages": 1}  # fmt: skip
        return {"tailored": t, "events": [f"{utc_now()} tailor: tailored (test)"]}

    monkeypatch.setattr(graph_module, "tailor", fake_tailor)
    app = create_app(s, extra_hosts=("testserver",))
    return s, TestClient(app), app.state.token


def start(services: Any, job_id: str, mode: str = "dry_run") -> dict:
    async def go() -> dict:
        async with fake_http(Routes({})) as http, driver.open_graph(services) as graph:
            return await driver.start(services, graph, job_id, mode, http=http)

    return asyncio.run(go())


def packet_hash(services: Any, app: dict) -> str:
    async def go() -> str:
        async with driver.open_graph(services) as graph:
            return (await driver.waiting_payload(graph, app))["packet_hash"]

    return asyncio.run(go())


# --------------------------------------------------------------------------
def test_pages_list_what_waits_and_escape_what_came_from_the_web(setup):
    s, client, _ = setup
    a = start(s, "lever:acme:1")
    start(s, "workday:acme:3")
    home = client.get("/")
    assert home.status_code == 200
    assert "&lt;script&gt;alert(1)&lt;/script&gt; Data Engineer" in home.text
    assert "<script>alert(1)" not in home.text
    assert ">handoff<" in home.text and ">approve<" in home.text
    page = client.get(f"/app/{a['id']}")
    assert packet_hash(s, a) in page.text and "Approve" in page.text
    assert client.get("/apps").status_code == 200 and client.get("/run").status_code == 200


def test_foreign_forms_and_hosts_are_refused(setup):
    s, client, token = setup
    a = start(s, "lever:acme:1")
    assert client.post(f"/app/{a['id']}/decide", data={"decision": "reject"}).status_code == 403
    foreign = client.post(f"/app/{a['id']}/decide", data={"decision": "reject", "csrf": token},
                          headers={"origin": "http://evil.example"})  # fmt: skip
    assert foreign.status_code == 403
    assert client.get("/", headers={"host": "evil.example"}).status_code == 400
    assert s.applications.get(a["id"])["stage"] == "waiting"  # nothing happened


def test_an_approval_resumes_the_thread(setup):
    s, client, token = setup
    a = start(s, "lever:acme:1")
    form = {"csrf": token, "decision": "approve", "packet_hash": packet_hash(s, a)}
    r = client.post(f"/app/{a['id']}/decide", data=form)
    assert r.status_code == 200  # the redirect, followed
    row = s.applications.get(a["id"])
    assert (row["stage"], row["outcome"]) == ("done", "approved_dry_run")
    assert "approved_dry_run" in client.get(f"/app/{a['id']}").text


def test_a_live_approval_needs_the_box_and_the_company_name(setup):
    s, client, token = setup
    a = start(s, "lever:acme:2", "live")
    form = {"csrf": token, "decision": "approve", "live": "1", "packet_hash": packet_hash(s, a)}
    r = client.post(f"/app/{a['id']}/decide", data={**form, "company": "acme two"})
    assert "Not sent: tick" in r.text and s.applications.get(a["id"])["stage"] == "waiting"
    client.post(f"/app/{a['id']}/decide", data={**form, "send": "on", "company": "Acme Two"})
    # The submit permission reached the submit node; the [submit] switch (off) stopped it.
    assert s.applications.get(a["id"])["outcome"] == "submit_disabled"


def test_a_busy_thread_queues_a_decision_but_never_a_live_approval(setup):
    s, client, token = setup
    h = start(s, "workday:acme:3")
    live = start(s, "lever:acme:2", "live")
    for app in (h, live):
        assert s.applications.take_lease(app["id"], "the-daily-run")
    r = client.post(f"/app/{h['id']}/done", data={"csrf": token, "done": "applied"})
    assert "Queued" in r.text
    assert [q["kind"] for q in s.applications.open_requests(h["id"])] == ["handoff"]
    r = client.post(f"/app/{live['id']}/decide",
                    data={"csrf": token, "decision": "approve", "live": "1", "send": "on",
                          "company": "Acme Two", "packet_hash": packet_hash(s, live)})  # fmt: skip
    assert "Busy" in r.text and s.applications.open_requests(live["id"]) == []


def test_questions_are_answered_in_the_page(setup, home):
    s, client, token = setup
    (home / "data" / "facts.toml").write_text("", encoding="utf-8")  # nothing known: all asked
    a = start(s, "lever:acme:1")
    assert a["waiting_kind"] == "questions"
    page = client.get(f"/app/{a['id']}").text
    assert 'name="q:first_name"' in page
    answers = {"q:first_name": "Jane", "q:last_name": "Example", "q:email": "jane@example.com",
               "q:phone": "555 0100"}  # fmt: skip
    client.post(f"/app/{a['id']}/answer", data={"csrf": token, **answers})
    assert s.applications.get(a["id"])["waiting_kind"] == "approve"


def test_a_saved_page_says_working_from_the_click_until_the_next_pause(setup, home, monkeypatch):
    s, client, token = setup
    (home / "data" / "facts.toml").write_text("", encoding="utf-8")  # nothing known: all asked
    a = start(s, "lever:acme:1")
    running: set[int] = client.app.state.running
    seen: dict[str, bool] = {}
    real = driver.apply_request

    async def watched(services, graph, req, **kw):
        # the page loaded now (before the lease is taken) must say "working"
        seen["running"] = req["application_id"] in running
        return await real(services, graph, req, **kw)

    monkeypatch.setattr(driver, "apply_request", watched)
    answers = {"q:first_name": "Jane", "q:last_name": "Example", "q:email": "jane@example.com",
               "q:phone": "555 0100"}  # fmt: skip
    client.post(f"/app/{a['id']}/answer", data={"csrf": token, **answers},
                follow_redirects=False)  # fmt: skip
    assert seen["running"] and a["id"] not in running  # marked at the click, cleared at the end

    running.add(a["id"])  # as the page looks while the resume runs
    page = client.get(f"/app/{a['id']}?msg=Working+on+it...").text
    assert f'content="3; url=/app/{a["id"]}"' in page  # refreshes, dropping the old message
    assert "Working…" in page and "Working on it..." not in page
    assert f'action="/app/{a["id"]}/' not in page  # no second Save while it runs
    running.discard(a["id"])
    assert "Working…" not in client.get(f"/app/{a['id']}").text


def test_closing_the_store_stops_its_batch_task(setup):
    s, _client, _ = setup

    async def go():
        async with driver.open_store(s) as store:
            task = store._task
        return task

    task = asyncio.run(go())
    assert task.done()  # stopped, not left for the garbage collector


def test_files_come_from_state_artifacts_only(setup, home):
    _s, client, _ = setup
    assert client.get("/artifacts/resumes/x/r.pdf").content == PDF
    assert client.get("/artifacts/%2e%2e/%2e%2e/data/facts.toml").status_code == 404
    assert artifact_url("state/artifacts/forms/a b/form.png") == "/artifacts/forms/a%20b/form.png"
    assert artifact_url("data/facts.toml") is None


def test_the_tracker_streams_its_progress(setup):
    from tests.fakes import mail_reader
    from tests.test_tracker import FakeMailbox, inbox

    s, client, token = setup
    assert client.get("/track/stream?csrf=wrong").status_code == 403
    s.gmail = FakeMailbox(inbox())
    s.models._cache["fast"] = mail_reader()  # noqa: SLF001
    text = client.get(f"/track/stream?csrf={token}").text
    assert '"step": "fetched"' in text and '"step": "done"' in text and "event: end" in text
