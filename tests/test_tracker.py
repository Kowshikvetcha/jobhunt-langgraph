"""The tracker (M8): rules, the batched classifier's checks, and the graph end to
end against a fake mailbox and a fake model (no Gmail, no network, no cost).

What these tests pin down (chapter 15, ADR-037/038):
* mail not about an application is ignored by rules, and its body never read
* several emails per LLM call; a missing, invented or swapped answer is asked
  again alone, and never used unchecked
* what the model sees is masked: your private values, every address, phone numbers
* code matches mail to applications; ambiguity and unknown companies go to you
* a job's stage only moves forward; a rejection ends it; runs are idempotent
"""

from __future__ import annotations

import time
from typing import Any

import pytest

from jobhunt.core.context import AppContext
from jobhunt.core.mail_store import MailStore
from jobhunt.core.settings import TrackerSettings
from jobhunt.tracker import prompts, rules
from jobhunt.tracker.graph import build
from tests.fakes import mail_reader


class FakeMailbox:
    """GmailReader's tracker calls, over a list of messages; counts body reads."""

    def __init__(self, messages: list[dict[str, Any]]) -> None:
        self.messages = {m["id"]: m for m in messages}
        self.body_reads: list[str] = []

    def add(self, m: dict[str, Any]) -> None:
        self.messages[m["id"]] = m

    def list_since(self, after_epoch: float, limit: int) -> list[str]:
        newest = sorted(self.messages.values(), key=lambda m: -m["received_epoch"])
        return [m["id"] for m in newest if m["received_epoch"] > after_epoch][:limit]

    def meta(self, msg_id: str) -> dict[str, Any]:
        m = self.messages[msg_id]
        return {k: m.get(k, "") for k in ("id", "received_epoch", "sender", "subject", "snippet")}

    def body(self, msg_id: str) -> str:
        self.body_reads.append(msg_id)
        return self.messages[msg_id]["body"]

    def health(self) -> tuple[bool, str]:
        return True, "fake"


def mail(i: int, sender: str, subject: str, body: str, snippet: str = "") -> dict[str, Any]:
    # Times from NOW (the test's own run): mail arrives after the applications
    # the fixture starts, as in life. (Fixed at import, the suite's later tests
    # saw applications newer than their mail, and nothing matched.)
    return {"id": f"m{i}", "received_epoch": int(time.time()) + 100 + i * 60, "sender": sender,
            "subject": subject, "snippet": snippet or body[:80], "body": body}  # fmt: skip


def inbox() -> list[dict[str, Any]]:
    return [
    mail(1, "Acme Analytics <no-reply@ats.example.com>", "Thank you for applying",
         "Hi Jane Example, we have received your application for Data Engineer at Acme "
         "Analytics. Our team will review it. Reply to jane@example.com, or call +91 98765 "
         "43210."),
    mail(2, "Weekly Digest <news@digest.example.org>", "Your weekly reading list",
         "Ten articles about gardening and travel."),
    mail(3, "Greenhouse <no-reply@ats.example.com>", "Your security code",
         "Your security code is AB12CD34."),
    mail(4, "Priya at Example Labs <priya@examplelabs.example.com>", "Interview: ML Engineer",
         "Thank you. We would like to schedule an interview for the ML Engineer role at "
         "Example Labs next week."),
    mail(5, "Beta Co Careers <careers@betaco.example.com>", "Your application",
         "Thank you for applying for the ML Engineer position at Beta Co. Unfortunately we "
         "will not move forward with your application."),
    mail(6, "Sam <sam@staffing.example.net>", "Exciting opportunity",
         "Hello, I came across your profile and have an opportunity you may like."),
    mail(7, "Gamma Corp <jobs@gamma.example.com>", "Application update",
         "Regarding your application for Analyst at Gamma Corp. Unfortunately the role is "
         "closed."),
    ]  # fmt: skip


JOBS = {  # job id -> (company, title)
    "gh:acme:1": ("Acme Analytics Pvt Ltd", "Data Engineer"),
    "lever:example:2": ("Example Labs", "ML Engineer"),
    "gh:beta:3": ("Beta Co", "Data Engineer"),
    "gh:beta:4": ("Beta Co", "ML Engineer"),
}


@pytest.fixture
def services(home, make_services):
    (home / "data" / "private_values.txt").write_text("Jane Example\n", encoding="utf-8")
    s = make_services(fast=mail_reader())
    s.settings.tracker.ats_domains = [*s.settings.tracker.ats_domains, "ats.example.com"]
    s.gmail = FakeMailbox(inbox())
    for job_id, (company, title) in JOBS.items():
        posting = {"id": job_id, "source": "greenhouse", "external_id": job_id,
                   "company": company, "title": title, "url": "https://x"}  # fmt: skip
        s.jobs.upsert_postings([posting], "d1")
        app = s.applications.create(job_id, "live", "v")
        s.attempts.record_manual(app["id"], job_id, "h")  # sent (applied by hand)
    return s


async def track(services: Any, **inputs: Any) -> tuple[dict, list[dict]]:
    graph = build().compile()
    progress: list[dict] = []
    summary: dict = {}
    async for mode, chunk in graph.astream(
        inputs, context=AppContext(services=services), stream_mode=["custom", "updates"],
        config={"max_concurrency": 2},
    ):  # fmt: skip
        if mode == "custom":
            progress.append(chunk)
        elif "finish" in chunk:
            summary = chunk["finish"]["summary"]
    return summary, progress


def stages(store: MailStore) -> dict[str, str]:
    return {r["job_id"]: r["stage"] for r in store.progress()}


# --------------------------------------------------------------------------
# the graph
# --------------------------------------------------------------------------
async def test_a_run_sorts_matches_and_moves_jobs_on(services):
    summary, progress = await track(services)

    assert summary["fetched"] == 7 and summary["ignored"] == 2  # digest + security code
    assert summary["sorted"] == {"confirmation": 1, "interview": 1, "rejection": 2,
                                 "recruiter": 1}  # fmt: skip
    assert summary["matched"] == 3 and summary["unmatched"] == ["m7"]  # Gamma: no application
    assert stages(services.mail) == {"gh:acme:1": "confirmation", "lever:example:2": "interview",
                                     "gh:beta:3": "applied", "gh:beta:4": "rejection"}  # fmt: skip
    beta = services.mail.get("m5")
    assert (beta["job_id"], beta["matched_by"]) == ("gh:beta:4", "company+title")
    assert "Unfortunately" in beta["evidence"]
    assert "no application to 'Gamma Corp'" in services.mail.get("m7")["reason"]
    # mail that is not about an application: its body was never downloaded
    assert sorted(services.gmail.body_reads) == ["m1", "m4", "m5", "m6", "m7"]
    assert progress[0] == {"step": "fetched", "new": 7, "listed": 7}


async def test_the_model_sees_masked_excerpts_only(services):
    await track(services)
    seen = "\n".join(services.models.chat("fast").prompts)
    assert "Jane Example" not in seen and "jane@example.com" not in seen
    assert "98765" not in seen and "[phone]" in seen
    assert "[private-" in seen  # the name and the addresses became placeholders
    assert "gardening" not in seen  # ignored mail never reaches the model
    # the quote stored for you (locally) is unmasked again
    assert "Jane Example" in services.mail.get("m1")["evidence"]


async def test_batches_run_in_parallel_one_call_each(services):
    services.settings.tracker.batch_size = 2
    await track(services)
    model = services.models.chat("fast")
    assert len(model.prompts) == 3  # 5 mails to sort, 2 per call
    assert all(p.count("<email id=") <= 2 for p in model.prompts)


@pytest.mark.parametrize("behaviour", ["drop", "invent", "crosstalk"])
async def test_a_bad_batch_answer_is_asked_again_alone(services, behaviour):
    services.models._cache["fast"] = mail_reader(behaviour)  # noqa: SLF001
    summary, _ = await track(services)
    assert summary["unclassified"] == 0
    assert summary["sorted"] == {"confirmation": 1, "interview": 1, "rejection": 2,
                                 "recruiter": 1}  # fmt: skip
    model = services.models.chat("fast")
    assert any(p.startswith("1 email(s)") for p in model.prompts)  # a single re-ask


async def test_an_answer_that_never_checks_out_is_not_used(services):
    services.models._cache["fast"] = mail_reader("always_invent")  # noqa: SLF001
    summary, _ = await track(services)
    assert summary["unclassified"] == 1
    bad = [r for r in services.mail.listing(statuses=("unclassified",))]
    assert len(bad) == 1 and bad[0]["reason"] == "its quote is not in that email"


async def test_a_second_run_reads_only_new_mail(services):
    await track(services)
    reads = len(services.gmail.body_reads)
    services.gmail.add(mail(8, "Acme Analytics <no-reply@ats.example.com>",
                            "Next steps", "Please complete the assessment for Data Engineer "
                            "at Acme Analytics by Friday."))  # fmt: skip
    summary, _ = await track(services)
    assert summary["fetched"] == 1 and summary["sorted"] == {"assessment": 1}
    assert len(services.gmail.body_reads) == reads + 1
    assert stages(services.mail)["gh:acme:1"] == "assessment"


async def test_with_the_llm_off_job_mail_waits(services):
    summary, _ = await track(services, llm=False)
    assert summary["sorted"] == {} and summary["still_pending"] == 5
    assert services.gmail.body_reads == []
    summary, _ = await track(services)  # the next run sorts what waited
    assert summary["fetched"] == 0 and sum(summary["sorted"].values()) == 5


async def test_the_budget_stops_sorting_and_mail_waits(home, make_services):
    s = make_services(cap=0.0, fast=mail_reader())
    s.gmail = FakeMailbox(inbox())
    summary, _ = await track(s)
    assert summary["sorted"] == {} and summary["still_pending"] == 5


async def test_without_gmail_the_run_says_so(services):
    from jobhunt.core.gmail import GmailUnavailable

    services.gmail = None
    with pytest.raises(GmailUnavailable, match="token_path"):
        await track(services)


# --------------------------------------------------------------------------
# rules
# --------------------------------------------------------------------------
# Test mail uses example.com addresses only (the pre-commit privacy guard
# refuses others), so the tests add a made-up ATS domain.
ATS = "ats.example.com"
CFG = TrackerSettings(ats_domains=[*TrackerSettings().ats_domains, ATS])


def meta(sender: str, subject: str, snippet: str = "") -> dict:
    return {"sender": sender, "subject": subject, "snippet": snippet}


def test_screen():
    acme = ["Acme Analytics"]
    assert rules.screen(meta("x <a@ats.example.com>", "Hello"), acme, CFG)[0]
    assert rules.screen(meta("Acme <hr@acme.example.com>", "Hello"), acme, CFG)[0]
    assert rules.screen(meta("x <a@b.example.com>", "Interview invite"), [], CFG)[0]
    assert not rules.screen(meta("x <a@b.example.com>", "Lunch on Friday?"), acme, CFG)[0]
    assert not rules.screen(
        meta("Alerts <a@jobs.example.com>", "Jobs for you: 25 new jobs"), [], CFG
    )[0]
    assert not rules.screen(meta("x <a@ats.example.com>", "Your security code"), [], CFG)[0]


def test_company_keys_and_matching_words():
    assert rules.company_keys("", "Acme Talent Team <jobs@acme.example.com>") == ["Acme", "example"]
    assert rules.company_keys("Beta Co", "x <no-reply@ats.example.com>")[0] == "Beta Co"
    assert rules.same_company("Acme", "Acme Analytics Pvt Ltd")
    assert not rules.same_company("Data Corp", "Data Labs")  # generic words alone: no
    assert not rules.same_company("Acme", "Acmeworks")
    assert rules.names_company("We are Acme Analytics", "Acme Analytics Pvt. Ltd.")


def test_match_takes_only_what_it_can_be_sure_of():
    cands = [
        {"application_id": 1, "job_id": "a", "company": "Beta Co", "title": "Data Engineer",
         "created_at": "2026-11-01T00:00:00Z", "sent": 1},
        {"application_id": 2, "job_id": "b", "company": "Beta Co", "title": "ML Engineer",
         "created_at": "2026-11-01T00:00:00Z", "sent": 1},
        {"application_id": 3, "job_id": "c", "company": "Late Inc", "title": "Analyst",
         "created_at": "2026-12-01T00:00:00Z", "sent": 1},
    ]  # fmt: skip
    m = {"received_at": "2026-11-20T00:00:00Z", "sender": "x <a@ats.example.com>",
         "company": "Beta Co", "role": "ML Engineer", "subject": ""}  # fmt: skip
    assert rules.match(m, cands) == (cands[1], "company+title")
    unclear, why = rules.match({**m, "role": "Engineer"}, cands)
    assert unclear is None and "2 applications" in why
    late, why = rules.match({**m, "company": "Late Inc"}, cands)  # applied AFTER the mail
    assert late is None and "no application" in why


def test_stages_only_move_forward(tmp_path):
    from jobhunt.core.db import open_domain_db

    conn = open_domain_db(tmp_path / "j.db")
    conn.execute("INSERT INTO jobs (id, source, external_id, first_seen, last_seen, "
                 "first_run_id) VALUES ('j', 's', 'j', 'x', 'x', 'r')")  # fmt: skip
    conn.execute("INSERT INTO mail (id, received_at, status, run_id) VALUES ('m', 'x', 'new', 'r')")
    conn.commit()
    store = MailStore(conn)
    assert store.advance("j", "interview", "2026-11-02", "m")
    assert not store.advance("j", "confirmation", "2026-11-03", "m")  # never backwards
    assert store.advance("j", "rejection", "2026-11-04", "m")
    assert not store.advance("j", "offer", "2026-11-05", "m")  # a rejection ends it
    assert not store.advance("j", "other", "2026-11-05", "m")


# --------------------------------------------------------------------------
# the batch check
# --------------------------------------------------------------------------
TEXTS = {"e1": "Subject: Thanks\n\nWe have received your application for Data Engineer.",
         "e2": "Subject: Update\n\nUnfortunately we will not move forward."}  # fmt: skip


def facts(eid: str, quote: str, category: str = "confirmation", **kw: str) -> prompts.MailFacts:
    return prompts.MailFacts(id=eid, category=category, evidence=quote, **kw)


def test_check_keeps_only_answers_backed_by_their_own_email():
    ok = facts("e1", "received your application", company="Nowhere Inc", role="Data Engineer")
    swapped = facts("e2", "received your application", "rejection")  # e1's quote on e2
    kept, problems = prompts.check(prompts.MailBatch(items=[ok, swapped]), TEXTS)
    assert set(kept) == {"e1"} and problems == {"e2": "its quote is not in that email"}
    assert kept["e1"].company == "" and kept["e1"].role == "Data Engineer"  # not in the mail
    twice = prompts.MailBatch(items=[ok, ok])
    assert prompts.check(twice, TEXTS)[1] == {"e1": "answered more than once", "e2": "no answer"}


def test_excerpts_are_masked_and_trimmed():
    from jobhunt.core.pii import Masker, literal_patterns

    masker = Masker(literal_patterns(["Jane Example"]))
    text = prompts.excerpt("Recruiter <r@acme.example.com>", "Hi Jane Example",
                           "Call me on +91 98765 43210. " + "x" * 5000, masker, 300)  # fmt: skip
    assert "Jane Example" not in text and "r@acme" not in text and "98765" not in text
    assert len(text) < 400
