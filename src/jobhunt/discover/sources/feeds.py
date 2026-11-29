"""Free remote-job feeds (ported from jh/sources.py). Every posting here is remote.

If a feed posting's URL points at an ATS posting (common on RemoteOK), the ATS
fields are filled in, so M6 can apply through that ATS directly.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from jobhunt.core.http import HttpClient
from jobhunt.discover.sources.base import Posting, SourceOptions, get_json
from jobhunt.discover.sources.links import detect_posting
from jobhunt.discover.sources.text import html_to_text


def _feed_posting(feed: str, job_id: object, **fields: str) -> Posting:
    url = fields.get("url") or ""
    posting: Posting = {
        "id": f"{feed}:{job_id}",
        "source": feed,
        "external_id": str(job_id),
        "company": fields.get("company") or "",
        "title": (fields.get("title") or "").strip(),
        "location": fields.get("location") or "Remote",
        "url": url,
        "posted_at": str(fields.get("posted_at") or "")[:19],
        "jd": fields.get("jd") or "",
        "ats": None,
        "board_token": None,
        "ats_job_id": None,
    }
    if hit := detect_posting(url):
        posting["ats"], posting["board_token"], posting["ats_job_id"] = hit
    return posting


async def remotive(http: HttpClient, opts: SourceOptions) -> list[Posting]:
    data = await get_json(http, "https://remotive.com/api/remote-jobs?limit=200")
    return [
        _feed_posting(
            "remotive",
            j["id"],
            company=j.get("company_name", ""),
            title=j.get("title", ""),
            location=j.get("candidate_required_location") or "Remote",
            url=j.get("url", ""),
            posted_at=j.get("publication_date", ""),
            jd=html_to_text(j.get("description", "")),
        )
        for j in data.get("jobs") or []
        if isinstance(j, dict) and j.get("id")
    ]


async def remoteok(http: HttpClient, opts: SourceOptions) -> list[Posting]:
    data = await get_json(http, "https://remoteok.com/api", expect=list)
    # The first element is the feed's legal notice, not a job.
    return [
        _feed_posting(
            "remoteok",
            j["id"],
            company=j.get("company", ""),
            title=j.get("position") or j.get("role") or "",
            location=j.get("location") or "Remote",
            url=j.get("apply_url") or j.get("url") or "",
            posted_at=j.get("date", ""),
            jd=html_to_text(j.get("description", "")),
        )
        for j in data[1:]
        if isinstance(j, dict) and j.get("id")
    ]


async def jobicy(http: HttpClient, opts: SourceOptions) -> list[Posting]:
    data = await get_json(http, "https://jobicy.com/api/v2/remote-jobs?count=50&tag=engineering")
    return [
        _feed_posting(
            "jobicy",
            j["id"],
            company=j.get("companyName", ""),
            title=j.get("jobTitle", ""),
            location=j.get("jobGeo") or "Remote",
            url=j.get("url", ""),
            posted_at=j.get("pubDate", ""),
            jd=html_to_text(j.get("jobDescription") or j.get("jobExcerpt") or ""),
        )
        for j in data.get("jobs") or []
        if isinstance(j, dict) and j.get("id")
    ]


FeedFetcher = Callable[[HttpClient, SourceOptions], Awaitable[list[Posting]]]

FEED_FETCHERS: dict[str, FeedFetcher] = {
    "remotive": remotive,
    "remoteok": remoteok,
    "jobicy": jobicy,
}
