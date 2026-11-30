"""Naukri as a discover source (M7, ADR-035): card parsing, search pages, and
the scan inside the discover graph — its idle timeout, heartbeats and progress
stream — in real headless Chrome against tests/naukri_site.py.

The real Naukri is never touched; what the fixtures look like was read live
(read-only) from the real site in M7.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import gc

import pytest
from langgraph.types import TimeoutPolicy

from jobhunt.core.context import AppContext
from jobhunt.core.settings import NaukriSettings
from jobhunt.discover.graph import build
from jobhunt.discover.sources import naukri
from jobhunt.triage.rules import required_years
from tests.browser_fakes import FIXTURES, FixtureBrowser, need_chrome  # noqa: F401
from tests.http_fakes import Routes, fake_http
from tests.naukri_site import LOGIN, NaukriSite

TODAY = dt.date(2026, 11, 30)
SEARCH = (FIXTURES / "naukri_search.html").read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# pure functions
# --------------------------------------------------------------------------
def test_cards_are_parsed_with_ids_ages_and_dates():
    cards = naukri.parse_cards(SEARCH, TODAY)
    by_id = {c["id"]: c for c in cards}
    # the card without a job id is dropped, never invented; the repeat stays a repeat
    assert [c["id"] for c in cards] == ["naukri:111111111111", "naukri:222222222222",
                                        "naukri:333333333333", "naukri:111111111111"]  # fmt: skip
    a = cards[0]
    assert (a["title"], a["company"], a["loc"], a["exp"]) == (
        "Data Engineer", "Acme Analytics", "Pune, Bengaluru", "3-6 Yrs")  # fmt: skip
    assert a["url"].endswith("-111111111111")  # tracking query dropped
    assert (a["age_days"], a["posted_at"]) == (0, "2026-11-30")
    assert by_id["naukri:222222222222"]["posted_at"] == "2026-11-28"
    assert by_id["naukri:333333333333"]["age_days"] == 21  # "3+ weeks ago": was None before M7


@pytest.mark.parametrize(
    ("text", "days"),
    [("Just now", 0), ("5 Hours Ago", 0), ("Today", 0), ("1 Day Ago", 1), ("30+ Days Ago", 30),
     ("3+ weeks ago", 21), ("a week ago", 7), ("1 month ago", 30), ("", None)],
)  # fmt: skip
def test_ages(text, days):
    assert naukri.parse_age_days(text) == days


def test_search_urls_and_daily_rotation():
    cfg = NaukriSettings(keywords=["data engineer", "ML Engineer"], cities=["pune"], experience=5)
    urls = naukri.search_urls(cfg)
    home = "https://www.naukri.com/"
    assert urls == [f"{home}data-engineer-jobs-in-pune?experience=5&jobAge=3",
                    f"{home}ml-engineer-jobs-in-pune?experience=5&jobAge=3"]  # fmt: skip
    assert naukri.rotate(urls, 1) == urls[::-1] and naukri.rotate(urls, 2) == urls
    assert naukri.search_urls(NaukriSettings(search_urls=["https://x"], keywords=["a"],
                                             cities=["b"])) == ["https://x"]  # fmt: skip


def test_login_pages_and_bot_checks_stop_reading():
    home = "https://www.naukri.com/"
    assert "login" in naukri.page_problem(f"{home}nlogin/login", "")
    assert "login" in naukri.page_problem(home, "Login Register Forgot Password")
    assert "captcha" in naukri.page_problem(home, "Please verify you are human")
    assert naukri.page_problem(f"{home}x", "Data Engineer Jobs") == ""


def test_the_description_carries_the_experience_band_triage_reads():
    card = naukri.parse_cards(SEARCH, TODAY)[1]
    text = naukri.describe(card, "Train and serve models.")
    assert "Experience: 4-8 years" in text and "Salary: 15-25 Lacs PA" in text
    assert required_years(text)[:2] == (4, 8)
    assert "Salary" not in naukri.describe(naukri.parse_cards(SEARCH, TODAY)[0])  # not disclosed


# --------------------------------------------------------------------------
# the scan, inside the discover graph
# --------------------------------------------------------------------------
@pytest.fixture
def site(home, make_services, monkeypatch, need_chrome):  # noqa: F811
    monkeypatch.setattr(naukri, "SETTLE_MS", 50)
    s = make_services()
    s.settings.discover.feeds = []
    cfg = s.settings.naukri
    cfg.enabled, cfg.keywords, cfg.cities = True, ["data engineer"], ["pune"]
    cfg.page_delay_seconds = cfg.job_delay_seconds = (0.0, 0.0)
    fake = NaukriSite()
    fake.add("111111111111")
    fake.add("222222222222", title="ML Engineer")
    s.browser = FixtureBrowser({"www.naukri.com": fake})
    return s, fake


async def scan(services, site_timeout: TimeoutPolicy | None = None, **inputs):
    graph = build(site=site_timeout or TimeoutPolicy(run_timeout=60, idle_timeout=20,
                                                     refresh_on="heartbeat")).compile()  # fmt: skip
    events, out = [], {"results": []}
    async with fake_http(Routes({})) as http:
        async for mode, chunk in graph.astream(
            {"only": ["site:naukri"], **inputs},
            context=AppContext(services=services, http=http),
            stream_mode=["custom", "updates"],
        ):
            if mode == "custom":
                events.append(chunk)
                continue
            for update in chunk.values():
                out["results"] += (update or {}).get("results", [])
                if (update or {}).get("summary"):
                    out["summary"] = update["summary"]
    return out, events


async def test_a_scan_saves_fresh_postings_with_their_full_description(site):
    services, fake = site
    out, events = await scan(services)

    [result] = out["results"]
    assert (result["source_id"], result["status"]) == ("site:naukri", "ok")
    assert (result["jobs_seen"], result["jobs_new"]) == (2, 2)  # the 3-week-old card is not saved
    jobs = {j["id"]: j for j in services.jobs.recent_jobs(10)}
    assert set(jobs) == {"naukri:111111111111", "naukri:222222222222"}
    row = services.jobs.conn.execute(
        "SELECT ats, ats_job_id, posted_at FROM jobs WHERE id = 'naukri:111111111111'"
    ).fetchone()
    assert tuple(row) == ("naukri", "111111111111", dt.date.today().isoformat())
    jd = services.jobs.job_text("naukri:111111111111")
    assert "design, build and run batch and streaming" in jd and "Experience: 3-6 years" in jd
    assert fake.job_hits("111111111111") == 1 and fake.job_hits("333333333333") == 0
    assert services.browser.calls == [{"attach": True}]  # always your logged-in Chrome
    # LEARN: what the node sent through runtime.stream_writer
    assert events == [{"source": "site:naukri", "page": 1, "of": 1, "cards": 2, "new": 2}]


async def test_a_second_scan_does_not_open_known_postings_again(site):
    services, fake = site
    await scan(services)
    out, _ = await scan(services)
    assert out["results"][0]["jobs_new"] == 0
    assert fake.job_hits("111111111111") == 1  # its description is already saved


async def test_new_postings_are_saved_only_with_their_description(site):
    services, fake = site
    services.settings.naukri.max_new_per_run = 1
    out, _ = await scan(services)
    assert out["results"][0]["jobs_new"] == 1  # the other waits: no snippet-only job
    assert services.jobs.count_jobs() == 1
    out, _ = await scan(services)  # the next run opens it
    assert out["results"][0]["jobs_new"] == 1 and services.jobs.count_jobs() == 2
    assert all(len(services.jobs.job_text(j["id"])) > 300 for j in services.jobs.recent_jobs(5))


async def test_a_login_wall_stops_the_scan_and_says_why(site):
    services, fake = site
    fake.search_body = LOGIN
    out, _ = await scan(services)
    [result] = out["results"]
    assert result["status"] == "error" and "log in to Naukri" in result["error"]
    assert services.jobs.count_jobs() == 0


async def test_a_page_that_never_loads_is_stopped_by_the_idle_timeout(site):
    services, fake = site
    fake.hang_search = True  # the fixture browser itself would give up only after 8 s
    # LEARN: no page loads -> no heartbeat -> the node is cancelled after 2 s
    # idle, the error handler records it, and the run still finishes.
    out, _ = await scan(services, TimeoutPolicy(run_timeout=60, idle_timeout=2,
                                                refresh_on="heartbeat"))  # fmt: skip
    [result] = out["results"]
    assert result["status"] == "error" and "NodeTimeoutError" in result["error"]
    assert out["summary"]["error"] == 1
    # Cancelling mid-request leaves Playwright's driver pipes for the garbage
    # collector; collect them while this test's event loop is still open.
    gc.collect()
    await asyncio.sleep(0.2)


async def test_naukri_is_not_scanned_unless_enabled(site):
    services, fake = site
    services.settings.naukri.enabled = False
    out, _ = await scan(services)
    assert out["results"] == [] and fake.hits == []


def test_settings_reject_inverted_delays():
    with pytest.raises(ValueError):
        NaukriSettings(page_delay_seconds=(5, 1))
