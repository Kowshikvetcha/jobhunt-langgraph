"""The console's dashboard (ADR-044): the view model on plain dicts, the
store's overview and not-applied queries, and the pages' safety headers.

The page tests reuse test_console's fixture (real threads on a test home).
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from jobhunt.web import view
from tests.test_console import packet_hash, setup, start  # noqa: F401  (the fixture)


# ----------------------------------------------------------------- view model
@pytest.mark.parametrize(
    ("stage", "outcome", "want"),
    [
        ("waiting", None, "waiting"),
        ("running", None, "running"),
        ("done", "submitted", "sent"),
        ("done", "applied_by_you", "sent"),
        ("done", "approved_dry_run", "dry_run"),
        ("rejected", "rejected_at_approval", "declined"),
        ("rejected", "skipped_by_you", "declined"),
        ("done", "posting_closed", "other"),
        ("done", "submit_disabled", "other"),
        ("failed", None, "other"),
    ],
)
def test_every_outcome_lands_in_one_bucket(stage, outcome, want):
    assert view.bucket(stage, outcome) == want


def test_the_ring_adds_up_and_starts_at_twelve():
    ring = view.donut([("a", "ok", 3), ("b", "warn", 0), ("c", "bad", 1)])
    assert [s["pct"] for s in ring] == [75.0, 0.0, 25.0]
    assert ring[0]["offset"] == "25.00" and ring[2]["offset"] == "-50.00"
    assert ring[1]["dash"] is None  # an empty part draws nothing
    assert view.donut([("a", "ok", 0)])[0]["pct"] == 0.0  # no division by zero


def test_bars_are_log_scaled_so_small_numbers_stay_visible():
    assert view.log_width(20000, 20000) == 100.0
    assert 10 < view.log_width(6, 20000) < 30  # linear would be 0.03 %
    assert view.log_width(0, 20000) == 0.0


def test_the_overview_counts_applied_and_not():
    data = {
        "postings": 21000,
        "verdicts": {"qualified": 22, "needs_me": 18, "skipped": 20960},
        "not_started": {"qualified": 2, "needs_me": 18},
        "outcomes": [
            {"stage": "done", "outcome": "submitted", "n": 6},
            {"stage": "done", "outcome": "approved_dry_run", "n": 9},
            {"stage": "rejected", "outcome": "rejected_at_approval", "n": 4},
            {"stage": "waiting", "outcome": None, "n": 1},
        ],
        "progress": {"confirmation": 4, "interview": 1},
        "today": {"portal": 10, "naukri": 0},
    }
    o = view.overview(data, SimpleNamespace(portal_per_day=10, naukri_per_day=5))
    assert o["buckets"]["sent"] == 6 and o["applications"] == 20
    assert o["not_applied"] == 20 and o["replies"] == 1 and o["talks"] == 1
    assert o["ring_total"] == 40  # 20 applications + 20 jobs not applied to
    assert [f["n"] for f in o["funnel"]] == [21000, 40, 20, 6, 1]
    assert o["funnel"][3]["rate"] == "30.0%"
    assert [m["w"] for m in o["meters"]] == [100.0, 0.0]


def test_the_stepper_follows_the_pause():
    app = {"stage": "waiting", "outcome": None}
    states = [s["state"] for s in view.steps(app, "approve")]
    assert states == ["done", "done", "current", "todo"]
    assert view.steps(app, "handoff")[2]["label"] == "Hand-off"
    dry = view.steps({"stage": "done", "outcome": "approved_dry_run"}, None)
    assert dry[3]["state"] == "stopped" and dry[3]["label"].startswith("Dry run")
    sent = view.steps({"stage": "done", "outcome": "submitted"}, None)
    assert {s["state"] for s in sent} == {"done"}


def test_times_read_short():
    assert view.when("2026-12-01T07:07:48Z") == "Dec 1, 07:07"
    assert view.when(None) == "" and view.when("soon") == "soon"


# ------------------------------------------------------------------ the store
def test_the_store_lists_jobs_kept_but_not_applied(setup):  # noqa: F811
    s, _client, _ = setup
    a = start(s, "lever:acme:1")
    left = {r["job_id"] for r in s.applications.not_applied()}
    assert left == {"lever:acme:2", "workday:acme:3"}
    o = s.applications.overview()
    assert o["not_started"] == {"qualified": 2} and o["postings"] == 3
    assert sum(r["n"] for r in o["outcomes"]) == 1 and o["today"]["portal"] == 1
    assert a["id"]


# ------------------------------------------------------------------ the pages
def test_the_dashboard_shows_applied_and_not(setup):  # noqa: F811
    s, client, _ = setup
    start(s, "lever:acme:1")
    home = client.get("/").text
    assert "Applied vs not" in home and "Not applied yet" in home
    assert home.count('class="hint"') >= 6 and "data-hint-toggle" in home  # what each part is
    assert "ML Engineer" in home  # a job with no application, on the board
    jobs = client.get("/jobs").text
    assert "Acme Two" in jobs and 'value="lever:acme:2"' in jobs  # with its Apply button
    assert "Acme One" not in jobs  # it has an application


def test_apply_starts_a_live_application_that_stops_for_you(setup):  # noqa: F811
    s, client, token = setup
    form = {"job_id": "lever:acme:2", "mode": "live"}
    assert client.post("/job/start", data=form).status_code == 403  # no form token
    r = client.post("/job/start", data={"csrf": token, **form})
    assert r.status_code == 200  # the redirect to the new application, followed
    rows = [a for a in s.applications.listing() if a["job_id"] == "lever:acme:2"]
    assert len(rows) == 1 and rows[0]["mode"] == "live"
    # prepared and paused at the approval: nothing is sent from a button on a list
    assert (rows[0]["stage"], rows[0]["waiting_kind"]) == ("waiting", "approve")
    again = client.post("/job/start", data={"csrf": token, **form})
    assert "already has an application in progress" in again.text
    assert len([a for a in s.applications.listing() if a["job_id"] == "lever:acme:2"]) == 1


def test_a_browser_form_post_with_its_own_origin_works_and_null_is_refused(setup):  # noqa: F811
    s, client, token = setup
    form = {"csrf": token, "job_id": "lever:acme:2", "mode": "dry_run"}
    null = client.post("/job/start", data=form, headers={"origin": "null"})
    assert null.status_code == 403 and s.applications.listing() == []  # opaque origin: refused
    own = client.post("/job/start", data=form, headers={"origin": "http://testserver"})
    assert own.status_code == 200 and len(s.applications.listing()) == 1  # how Chrome posts


def test_an_ended_attempt_offers_apply_but_a_sent_job_never(setup):  # noqa: F811
    s, client, token = setup
    a = start(s, "lever:acme:1")
    client.post(f"/app/{a['id']}/decide", data={"csrf": token, "decision": "approve",
                                                "packet_hash": packet_hash(s, a)})  # fmt: skip
    assert s.applications.get(a["id"])["outcome"] == "approved_dry_run"
    page = client.get(f"/app/{a['id']}").text
    assert "Apply to this job" in page and 'action="/job/start"' in page
    s.applications.update(a["id"], outcome="submitted")
    assert s.applications.job_status("lever:acme:1") == {"sent": True, "open_id": None}
    assert 'action="/job/start"' not in client.get(f"/app/{a['id']}").text
    r = client.post("/job/start", data={"csrf": token, "job_id": "lever:acme:1", "mode": "live"})
    assert "Already sent" in r.text
    assert len([x for x in s.applications.listing() if x["job_id"] == "lever:acme:1"]) == 1


def test_pages_allow_only_their_own_script_and_style(setup):  # noqa: F811
    s, client, _ = setup
    a = start(s, "lever:acme:1")
    for url in ("/", "/apps", "/jobs", "/progress", "/run", f"/app/{a['id']}"):
        r = client.get(url)
        assert r.status_code == 200, url
        csp = r.headers["content-security-policy"]
        assert "script-src 'self'" in csp and "style-src 'self'" in csp
        # nothing the policy would block: no inline script, style or handler
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", r.text), url
        assert not re.search(r"\sstyle=|<style|\son[a-z]+=", r.text), url
        # never "no-referrer": Chrome then posts forms with `Origin: null`, which
        # checked_form refuses, so every button in a real browser would fail
        assert r.headers["referrer-policy"] == "same-origin", url
    css = client.get("/static/console.css")
    assert css.status_code == 200 and "text/css" in css.headers["content-type"]
    assert client.get("/static/console.js").status_code == 200
    pdf = client.get("/artifacts/resumes/x/r.pdf")  # the browser's own viewer: no CSP
    assert "content-security-policy" not in pdf.headers
