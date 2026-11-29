"""Board fetchers and feeds against synthetic payloads (no network)."""

from __future__ import annotations

import pytest

from jobhunt.discover.sources import (
    BOARD_FETCHERS,
    FEED_FETCHERS,
    BoardNotFound,
    SourceError,
    SourceOptions,
    detect_posting,
    extract_board_links,
)
from jobhunt.discover.sources.text import html_to_text
from tests.http_fakes import Routes, fake_http

OPTS = SourceOptions()

GH = "https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true"
LEVER = "https://api.lever.co/v0/postings/acme?mode=json"
ASHBY = "https://api.ashbyhq.com/posting-api/job-board/acme?includeCompensation=true"
WORKABLE = "https://apply.workable.com/api/v1/widget/accounts/acme?details=true"
SR = "https://api.smartrecruiters.com/v1/companies/Acme/postings?limit=100"
RECRUITEE = "https://acme.recruitee.com/api/offers/"
BREEZY = "https://acme.breezy.hr/json"

PAYLOADS = {
    GH: {
        "jobs": [
            {
                "id": 101,
                "title": "ML Engineer",
                "location": {"name": "Remote"},
                "absolute_url": "https://boards.greenhouse.io/acme/jobs/101",
                "updated_at": "2026-11-01T00:00:00Z",
                "content": "&lt;p&gt;Build &amp;amp; ship models&lt;/p&gt;",
            }
        ]
    },
    LEVER: [
        {
            "id": "1b2c3d4e-0000-0000-0000-000000000001",
            "text": "Data Engineer",
            "categories": {"location": "Pune"},
            "hostedUrl": "https://jobs.lever.co/acme/1b2c3d4e-0000-0000-0000-000000000001",
            "createdAt": 1700000000000,
            "description": "<p>Intro</p>",
            "lists": [{"text": "Requirements", "content": "<li>Python</li>"}],
            "additional": "<p>Remote friendly</p>",
        }
    ],
    ASHBY: {
        "jobs": [
            {
                "id": "a1",
                "title": " AI Engineer ",
                "location": "Bengaluru",
                "secondaryLocations": [{"location": "Pune"}],
                "isRemote": True,
                "jobUrl": "https://jobs.ashbyhq.com/acme/a1",
                "publishedAt": "2026-11-01",
                "descriptionPlain": "LLM work",
            },
            {"id": "a2", "title": "Hidden", "isListed": False},
        ]
    },
    WORKABLE: {
        "name": "Acme Inc",
        "jobs": [
            {
                "shortcode": "ABC123",
                "title": "Analyst",
                "locations": [{"city": "Pune", "country": "India"}],
                "telecommuting": True,
                "published_on": "2026-11-01",
                "description": "<p>SQL</p>",
            }
        ],
    },
    SR + "&offset=0": {
        "totalFound": 1,
        "content": [
            {
                "id": "s1",
                "name": "BI Analyst",
                "location": {"city": "Pune", "region": "MH", "country": "in"},
                "company": {"name": "Acme Group"},
                "releasedDate": "2026-11-01",
            }
        ],
    },
    RECRUITEE: {
        "offers": [
            {
                "id": 5,
                "slug": "ml-eng",
                "title": "ML Eng",
                "status": "published",
                "locations": [{"city": "Berlin", "country": "Germany"}],
                "remote": True,
                "description": "<p>Models</p>",
                "requirements": "<p>PyTorch</p>",
                "careers_url": "https://acme.recruitee.com/o/ml-eng",
                "company_name": "Acme",
            },
            {"id": 6, "slug": "draft", "title": "Draft", "status": "draft"},
        ]
    },
    BREEZY: [
        {
            "id": "b-1",
            "friendly_id": "abc",
            "name": "Developer",
            "location": {"name": "Anywhere", "is_remote": True},
            "company": {"name": "Acme"},
            "url": "https://acme.breezy.hr/p/abc",
            "published_date": "2026-11-01",
        }
    ],
}


@pytest.mark.parametrize(
    ("ats", "token", "expected_id", "expected_location", "has_jd"),
    [
        ("greenhouse", "acme", "greenhouse:acme:101", "Remote", True),
        ("lever", "acme", "lever:acme:1b2c3d4e-0000-0000-0000-000000000001", "Pune", True),
        ("ashby", "acme", "ashby:acme:a1", "Bengaluru / Pune, Remote", True),
        ("workable", "acme", "workable:acme:ABC123", "Pune, India, Remote", True),
        ("smartrecruiters", "Acme", "smartrecruiters:Acme:s1", "Pune, MH, IN", False),
        ("recruitee", "acme", "recruitee:acme:ml-eng", "Berlin, Germany, Remote", True),
        ("breezy", "acme", "breezy:acme:abc", "Anywhere, Remote", False),
    ],
)
async def test_each_ats_normalises_postings(ats, token, expected_id, expected_location, has_jd):
    async with fake_http(Routes(PAYLOADS)) as http:
        postings = await BOARD_FETCHERS[ats](http, token, OPTS)
    assert len(postings) == 1  # unlisted / draft postings are skipped
    p = postings[0]
    assert p["id"] == expected_id
    assert p["location"] == expected_location
    assert p["ats"] == ats and p["board_token"] == token
    assert bool(p["jd"]) is has_jd
    assert p["title"] == p["title"].strip() and p["url"].startswith("https://")


def test_greenhouse_double_escaped_html_becomes_text():
    assert html_to_text("&lt;p&gt;Build &amp;amp; ship&lt;/p&gt;") == "Build & ship"


@pytest.mark.parametrize(
    "text",
    [
        "&lt;p&gt;a &amp;amp; b&lt;/p&gt;",
        "&amp;lt;script&amp;gt; stays text",
        "caf&eacute; &#8217;quoted&#8217; &quot;x&quot; &#39;y&#39; &nbsp;",
        "no entities at all",
        "&lt&gt broken &amp",
    ],
)
def test_fast_unescape_matches_stdlib(text):
    from html import unescape

    from jobhunt.discover.sources.text import _fast_unescape

    assert _fast_unescape(text) == unescape(text)


async def test_lever_jd_includes_intro_lists_and_closing():
    async with fake_http(Routes(PAYLOADS)) as http:
        [p] = await BOARD_FETCHERS["lever"](http, "acme", OPTS)
    assert "Intro" in p["jd"] and "Requirements: Python" in p["jd"] and "Remote" in p["jd"]


async def test_large_smartrecruiters_board_reads_one_country():
    big = {"totalFound": 350, "content": [{"id": "x", "name": "Anything"}]}
    india = {"totalFound": 1, "content": [{"id": "s9", "name": "Local role"}]}
    routes = Routes({SR + "&offset=0": big, SR + "&offset=0&country=in": india})
    async with fake_http(routes) as http:
        postings = await BOARD_FETCHERS["smartrecruiters"](
            http, "Acme", SourceOptions(large_board_country="in")
        )
    assert [p["id"] for p in postings] == ["smartrecruiters:Acme:s9"]


async def test_404_is_board_not_found_and_bad_shape_is_source_error():
    routes = Routes({GH: {"unexpected": True}, LEVER: {"not": "a list"}})
    async with fake_http(routes) as http:
        with pytest.raises(BoardNotFound):
            await BOARD_FETCHERS["ashby"](http, "acme", OPTS)  # unknown URL -> 404
        with pytest.raises(SourceError, match="expected a JSON list"):
            await BOARD_FETCHERS["lever"](http, "acme", OPTS)
        # a dict without "jobs" is an empty board, not an error
        assert await BOARD_FETCHERS["greenhouse"](http, "acme", OPTS) == []


async def test_403_and_non_json_are_source_errors():
    routes = Routes({GH: 403, LEVER: "<html>login</html>"})
    async with fake_http(routes) as http:
        with pytest.raises(SourceError, match="HTTP 403"):
            await BOARD_FETCHERS["greenhouse"](http, "acme", OPTS)
        with pytest.raises(SourceError, match="not JSON"):
            await BOARD_FETCHERS["lever"](http, "acme", OPTS)


async def test_feeds_normalise_and_detect_ats_postings():
    routes = Routes(
        {
            "https://remotive.com/api/remote-jobs?limit=200": {
                "jobs": [{"id": 1, "title": "Eng", "url": "https://remotive.com/x"}]
            },
            "https://remoteok.com/api": [
                {"legal": "notice, not a job"},
                {
                    "id": "9",
                    "position": "ML Eng",
                    "company": "Bar",
                    "apply_url": "https://boards.greenhouse.io/bar/jobs/555",
                },
            ],
            "https://jobicy.com/api/v2/remote-jobs?count=50&tag=engineering": {
                "jobs": [{"id": 7, "jobTitle": "Dev", "jobGeo": "Anywhere"}]
            },
        }
    )
    async with fake_http(routes) as http:
        remotive = await FEED_FETCHERS["remotive"](http, OPTS)
        remoteok = await FEED_FETCHERS["remoteok"](http, OPTS)
        jobicy = await FEED_FETCHERS["jobicy"](http, OPTS)
    assert remotive[0]["id"] == "remotive:1" and remotive[0]["location"] == "Remote"
    assert remotive[0]["ats"] is None
    assert len(remoteok) == 1  # the legal notice is skipped
    assert (remoteok[0]["ats"], remoteok[0]["board_token"], remoteok[0]["ats_job_id"]) == (
        "greenhouse",
        "bar",
        "555",
    )
    assert jobicy[0]["location"] == "Anywhere"


def test_extract_board_links():
    text = (
        "Apply: https://jobs.lever.co/newco/1234 or https://boards.greenhouse.io/embed/job_app?"
        "for=embedco&token=1 or https://job-boards.greenhouse.io/acme. "
        "Assets: https://assets-cdn.breezy.hr/x.png https://acme.recruitee.com/o/x "
        "https://boards.greenhouse.io/jobs/1"
    )
    assert extract_board_links(text) == {
        ("lever", "newco"),
        ("greenhouse", "embedco"),
        ("greenhouse", "acme"),
        ("recruitee", "acme"),
    }


def test_detect_posting():
    assert detect_posting("https://jobs.ashbyhq.com/acme/0b8f0c6e-1111-2222-3333-444455556666") == (
        "ashby",
        "acme",
        "0b8f0c6e-1111-2222-3333-444455556666",
    )
    assert detect_posting("https://example.com/careers/1") is None
