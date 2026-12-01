"""Live submit, end to end, against the local form in real headless Chrome.

What this pins down (docs/learn/13-side-effects.md, ADR-030):
* a live approval with your submit permission refills, re-verifies, records
  the click FIRST, clicks once, and sees the confirmation
* no permission, the master switch off, unhealthy Gmail, too many unresolved
  attempts, a changed résumé file: nothing is clicked
* an emailed security code is read from Gmail and entered
* no confirmation -> "did it go through?" -> your answer is recorded
* a recorded click is NEVER repeated, whatever brought the node back
* a form that changed since you approved goes back to you, unclicked
Every step opens a new graph and checkpointer (a new "process").
"""

from __future__ import annotations

import hashlib
from types import SimpleNamespace
from typing import Any

import pytest

from jobhunt.apply import driver
from jobhunt.apply import graph as graph_module
from jobhunt.apply.channels import greenhouse
from jobhunt.apply.driver import open_graph, thread_config
from jobhunt.apply.submit import submit
from jobhunt.core.context import AppContext
from jobhunt.core.jobs import utc_now
from tests.browser_fakes import FixtureBrowser, form_html
from tests.fakes import BagOfWordsEmbeddings
from tests.http_fakes import Routes, fake_http
from tests.test_application_form import API, FACTS, FORM, JOB

pytestmark = pytest.mark.usefixtures("need_chrome")
ANSWERS = {"question_1": "No", "question_2": "30 days", "question_3": "The data platform."}
PDF = b"%PDF-1.4 the tailored resume"


class FakeGmail:
    def __init__(self, codes: list[str | None] | None = None, healthy: bool = True,
                 receipts: list[str | None] | None = None) -> None:  # fmt: skip
        self.codes, self.healthy, self.calls = list(codes or []), healthy, 0
        self.receipts, self.receipt_calls = list(receipts or []), 0

    def receipt(self, since: float, company: str) -> str | None:
        self.receipt_calls += 1
        return self.receipts.pop(0) if self.receipts else None

    def health(self) -> tuple[bool, str]:
        return (self.healthy, "fake Gmail" if self.healthy else "Gmail check failed: token expired")

    def security_code(self, since: float, company: str, used: set[str]) -> str | None:
        self.calls += 1
        return self.codes.pop(0) if self.codes else None


@pytest.fixture
def services(home, make_services, monkeypatch):
    (home / "data" / "facts.toml").write_text(FACTS, encoding="utf-8")
    s = make_services(embeddings=BagOfWordsEmbeddings())
    s.settings.answers.llm = False
    s.settings.submit.enabled = True
    s.settings.submit.confirm_timeout_seconds = 2
    s.settings.submit.otp_poll_seconds = 0.05
    s.settings.submit.after_code_timeout_seconds = 2
    s.settings.submit.receipt_timeout_seconds = 0.3
    s.gmail = FakeGmail()
    s.browser = FixtureBrowser({"job-boards.greenhouse.io": form_html(submit_mode="confirm")})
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
    pdf = home / "state" / "artifacts" / "resumes" / "x" / "Jane_Example_Acme.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(PDF)

    async def fake_tailor(state):
        return {"tailored": {"status": "tailored", "pdf": True,
                             "sha256": hashlib.sha256(PDF).hexdigest(),
                             "file": "state/artifacts/resumes/x/Jane_Example_Acme.pdf"},
                "events": [f"{utc_now()} tailor: tailored (test)"]}  # fmt: skip

    monkeypatch.setattr(graph_module, "tailor", fake_tailor)
    monkeypatch.setattr(greenhouse, "UPLOAD_SETTLE_MS", 0)
    return s


async def to_approval(services: Any) -> dict:
    routes = Routes({API: FORM})
    async with open_graph(services) as graph, fake_http(routes) as http:
        app = await driver.start(services, graph, JOB, "live", http=http)
        app = await driver.answer_questions(services, graph, app["id"], ANSWERS, http=http)
    assert app["waiting_kind"] == "approve", app.get("last_error")
    return app


async def approve(services: Any, app: dict, allow_submit: bool = True) -> tuple[dict, dict]:
    async with open_graph(services) as graph:
        done = await driver.decide(services, graph, app["id"], "approve",
                                   allow_submit=allow_submit)  # fmt: skip
        state = (await graph.aget_state(thread_config(app))).values
    return done, state


# --------------------------------------------------------------------------
async def test_a_live_approval_submits_once_and_is_confirmed(services):
    app = await to_approval(services)
    done, state = await approve(services, app)

    assert (done["stage"], done["outcome"]) == ("done", "submitted"), (
        state.get("outcome"), state["events"][-3:])  # fmt: skip
    assert state["outcome"]["submitted"] is True
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "confirmed" and attempt["clicked_at"]
    assert attempt["packet_hash"] == state["packet_hash"]
    assert services.browser.submits == [0, 1]  # the dry-run fill never pressed it; submit once
    assert (services.settings.paths.root / state["outcome"]["screenshot"]).exists()


async def test_without_your_submit_permission_nothing_is_sent(services):
    app = await to_approval(services)
    done, state = await approve(services, app, allow_submit=False)
    assert done["outcome"] == "not_submitted" and state["outcome"]["submitted"] is False
    assert services.attempts.listing() == [] and len(services.browser.pages) == 1


async def test_the_master_switch_off_means_nothing_is_sent(services):
    services.settings.submit.enabled = False
    app = await to_approval(services)
    done, _ = await approve(services, app)
    assert done["outcome"] == "submit_disabled" and services.attempts.listing() == []


async def test_the_emailed_security_code_is_read_and_entered(services):
    services.browser.routes = {"job-boards.greenhouse.io": form_html(submit_mode="otp")}
    services.gmail = FakeGmail(codes=[None, "AB12CD34"])  # arrives on the second look
    app = await to_approval(services)
    done, _ = await approve(services, app)

    assert done["outcome"] == "submitted"
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "confirmed" and attempt["otp"] == "AB12CD34"
    assert services.attempts.otp_used() == {"AB12CD34"} and services.gmail.calls == 2


async def test_no_confirmation_asks_you_and_records_your_answer(services):
    services.browser.routes = {"job-boards.greenhouse.io": form_html(submit_mode="silent")}
    app = await to_approval(services)
    done, state = await approve(services, app)

    assert (done["stage"], done["waiting_kind"]) == ("waiting", "check_sent")
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "submit_unconfirmed" and "no confirmation" in attempt["detail"]
    async with open_graph(services) as graph:
        payload = await driver.waiting_payload(graph, app)
        assert payload["kind"] == "check_sent" and payload["attempt_id"] == attempt["id"]
        done = await driver.answer_sent(services, graph, app["id"], "not_sent", "nothing in email")
    assert (done["stage"], done["outcome"]) == ("done", "not_sent")
    assert services.attempts.get(attempt["id"])["status"] == "not_sent"
    assert services.browser.submits == [0, 1]  # clicked once; asked, never clicked again


async def test_the_companys_thank_you_mail_confirms_a_silent_page(services):
    # seen live: the page was still spinning when the wait ended; the
    # "Thank you for applying" mail came 20-80 s after the click
    services.browser.routes = {"job-boards.greenhouse.io": form_html(submit_mode="silent")}
    services.gmail = FakeGmail(receipts=[None, "Thank you for applying to Acme"])
    app = await to_approval(services)
    done, _ = await approve(services, app)

    assert done["outcome"] == "submitted"
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "confirmed" and "email" in attempt["detail"]
    assert services.browser.submits == [0, 1] and services.gmail.receipt_calls == 2


async def test_no_code_entered_means_no_receipt_counts(services):
    # the code never arrived: this run cannot have finished the form, so a
    # receipt (from an application finished elsewhere) is not taken as proof
    services.browser.routes = {"job-boards.greenhouse.io": form_html(submit_mode="otp")}
    services.settings.submit.otp_timeout_seconds = 0.2
    services.gmail = FakeGmail(codes=[], receipts=["Thank you for applying to Acme"])
    app = await to_approval(services)
    done, _ = await approve(services, app)

    assert (done["stage"], done["waiting_kind"]) == ("waiting", "check_sent")
    assert services.gmail.receipt_calls == 0


async def test_a_recorded_click_is_never_repeated(services):
    app = await to_approval(services)
    # As if an earlier run recorded its click and then the process died.
    snap_hash = (await _state(services, app))["packet_hash"]
    a = services.attempts.claim(app["id"], JOB, snap_hash)
    services.attempts.mark_clicked(a["id"])
    done, state = await approve(services, app)

    assert (done["stage"], done["waiting_kind"]) == ("waiting", "check_sent")
    assert "never clicked twice" in state["outcome"]["reason"]
    assert len(services.browser.pages) == 1  # no browser was even opened to submit


async def test_a_changed_form_goes_back_for_your_approval(services):
    app = await to_approval(services)
    first_hash = (await _state(services, app))["packet_hash"]
    extra = '<label for="school--0">School*</label><input id="school--0" aria-required="true">'
    services.browser.routes = {"job-boards.greenhouse.io": form_html(extra, submit_mode="confirm")}
    done, state = await approve(services, app)

    assert (done["stage"], done["waiting_kind"]) == ("waiting", "approve")  # asked again
    assert state["packet_hash"] != first_hash
    assert state["packet"]["form"]["status"] == "problems"  # the refill shows what changed
    [attempt] = services.attempts.listing()
    assert attempt["status"] == "not_sent" and "refused before the click" in attempt["detail"]
    assert all(n == 0 for n in services.browser.submits)  # nothing was ever submitted


async def _state(services: Any, app: dict) -> dict:
    async with open_graph(services) as graph:
        return (await graph.aget_state(thread_config(app))).values


# --------------------------------------------------------------------------
# gates, called directly (no browser is opened for any of them)
# --------------------------------------------------------------------------
async def _gate(services: Any, app: dict, **state_changes: Any) -> dict:
    state = {**(await _state(services, app)), **state_changes}
    state["approval"] = {"decision": "approve", "packet_hash": state["packet_hash"]}
    runtime = SimpleNamespace(context=AppContext(services=services, mode="live",
                                                 allow_submit=True))  # fmt: skip
    return (await submit(state, runtime))["outcome"]


async def test_gates_refuse_before_any_click(services):
    app = await to_approval(services)
    pages = len(services.browser.pages)

    services.gmail = FakeGmail(healthy=False)
    assert (await _gate(services, app))["reason"].endswith("token expired")
    services.gmail = None
    assert "Gmail is not configured" in (await _gate(services, app))["reason"]
    services.gmail = FakeGmail()

    tailored = {**(await _state(services, app))["tailored"], "sha256": "0" * 64}
    assert "résumé file changed" in (await _gate(services, app, tailored=tailored))["reason"]

    conn = services.attempts._conn
    for i in range(3):  # three other jobs whose submits wait for your answer
        jid = f"greenhouse:other:{i}"
        services.jobs.upsert_postings([{"id": jid, "source": "greenhouse", "external_id": str(i),
                                        "title": "T", "company": "C", "location": "", "url": "",
                                        "jd": "", "ats": None, "board_token": None,
                                        "ats_job_id": None}], "d1")  # fmt: skip
        other = services.applications.create(jid, "live", "v")
        with conn:  # commit each insert: other connections write in between
            conn.execute("INSERT INTO attempts (application_id, job_id, status, packet_hash, "
                         "started_at) VALUES (?, ?, 'submit_unconfirmed', 'h', ?)",
                         (other["id"], jid, utc_now()))  # fmt: skip
    out = await _gate(services, app)
    assert out["status"] == "refused" and "3 attempts wait for your answer" in out["reason"]
    assert len(services.browser.pages) == pages  # none of the gates opened a browser
