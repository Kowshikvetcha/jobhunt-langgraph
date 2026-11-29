"""Public ATS job boards: one async fetcher per ATS (ported from jh/sources.py and
jh/boards.py). Each reads the board's public list endpoint — no browser, no login —
and returns `Posting`s.

    greenhouse       boards-api.greenhouse.io        JD inline (content=true)
    lever            api.lever.co                    JD inline
    ashby            api.ashbyhq.com/posting-api     JD inline
    workable         apply.workable.com widget API   JD inline (details=true)
    smartrecruiters  api.smartrecruiters.com         list only; JD fetched later (sr_jd)
    recruitee        <co>.recruitee.com/api/offers   JD inline (description + requirements)
    breezy           <co>.breezy.hr/json             list only; JD from the posting page

What changed in the port: the old fetchers returned [] on *any* failure, so a
board that was down looked exactly like a board with no jobs. Here a 404 raises
`BoardNotFound`, a 429/5xx raises `TransientHTTPError` (retried by the graph),
and a payload of the wrong shape raises `SourceError` (recorded as an error).
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable

from jobhunt.core.http import HttpClient
from jobhunt.discover.sources.base import Posting, SourceOptions, get_json, loc
from jobhunt.discover.sources.text import html_to_text

# Posting page URLs (where the application form lives), by ATS.
APPLY_TEMPLATES = {
    "greenhouse": "https://boards.greenhouse.io/{token}/jobs/{id}",
    "lever": "https://jobs.lever.co/{token}/{id}",
    "ashby": "https://jobs.ashbyhq.com/{token}/{id}",
    "smartrecruiters": "https://jobs.smartrecruiters.com/{token}/{id}",
    "workable": "https://apply.workable.com/{token}/j/{id}/",
    "recruitee": "https://{token}.recruitee.com/o/{id}",  # id = offer slug
    "breezy": "https://{token}.breezy.hr/p/{id}",  # id = friendly_id
}

SR_PAGE = 100
SR_MAX_PAGES = 5
SR_LARGE_BOARD = 300  # above this, read only `large_board_country` (if set)


def _posting(ats: str, token: str, job_id: str, **fields: str) -> Posting:
    return {
        "id": f"{ats}:{token}:{job_id}",
        "source": ats,
        "external_id": fields.pop("external_id", job_id),
        "company": fields.get("company") or token,
        "title": (fields.get("title") or "").strip(),
        "location": fields.get("location") or "",
        "url": fields.get("url") or APPLY_TEMPLATES[ats].format(token=token, id=job_id),
        "posted_at": str(fields.get("posted_at") or ""),
        "jd": fields.get("jd") or "",
        "ats": ats,
        "board_token": token,
        "ats_job_id": job_id,
    }


async def greenhouse(http: HttpClient, token: str, opts: SourceOptions) -> list[Posting]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    data = await get_json(http, url)
    return [
        _posting(
            "greenhouse",
            token,
            str(j["id"]),
            title=j.get("title", ""),
            location=(j.get("location") or {}).get("name", ""),
            url=j.get("absolute_url", ""),
            posted_at=j.get("updated_at", ""),
            jd=html_to_text(j.get("content") or ""),
        )
        for j in data.get("jobs") or []
        if isinstance(j, dict) and j.get("id")
    ]


async def lever(http: HttpClient, token: str, opts: SourceOptions) -> list[Posting]:
    data = await get_json(http, f"https://api.lever.co/v0/postings/{token}?mode=json", expect=list)
    out = []
    for j in data:
        if not isinstance(j, dict) or not j.get("id"):
            continue
        lists = "\n\n".join(
            f"{p.get('text') or ''}: {p.get('content') or ''}"
            for p in j.get("lists") or []
            if (p.get("content") or "").strip()
        )
        # The intro paragraph and closing section carry stack words too
        # (often the remote/location terms).
        jd = "\n\n".join(
            x for x in (j.get("description") or "", lists, j.get("additional") or "") if x.strip()
        )
        out.append(
            _posting(
                "lever",
                token,
                str(j["id"]),
                title=j.get("text", ""),
                location=(j.get("categories") or {}).get("location", ""),
                url=j.get("hostedUrl") or j.get("applyUrl") or "",
                posted_at=j.get("createdAt") or "",
                jd=html_to_text(jd),
            )
        )
    return out


async def ashby(http: HttpClient, token: str, opts: SourceOptions) -> list[Posting]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true"
    data = await get_json(http, url)
    out = []
    for j in data.get("jobs") or []:
        if not isinstance(j, dict) or j.get("isListed") is False or not j.get("id"):
            continue
        locations = [j.get("location") or ""] + [
            (s or {}).get("location") or "" for s in j.get("secondaryLocations") or []
        ]
        location = " / ".join(x for x in locations if x)
        if j.get("isRemote") and "remote" not in location.lower():
            location = loc(location, "Remote")
        out.append(
            _posting(
                "ashby",
                token,
                str(j["id"]),
                title=j.get("title") or "",
                location=location,
                url=j.get("jobUrl") or "",
                posted_at=j.get("publishedAt") or "",
                jd=j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml") or ""),
            )
        )
    return out


async def workable(http: HttpClient, token: str, opts: SourceOptions) -> list[Posting]:
    url = f"https://apply.workable.com/api/v1/widget/accounts/{token}?details=true"
    data = await get_json(http, url)
    company = (data.get("name") or token).strip()
    out = []
    for j in data.get("jobs") or []:
        shortcode = (j or {}).get("shortcode")
        if not shortcode:
            continue
        locations = [
            loc(x.get("city"), x.get("country"))
            for x in j.get("locations") or []
            if isinstance(x, dict)
        ]
        location = " / ".join(x for x in locations if x) or loc(
            j.get("city"), j.get("state"), j.get("country")
        )
        if j.get("telecommuting") and "remote" not in location.lower():
            location = loc(location, "Remote")
        out.append(
            _posting(
                "workable",
                token,
                shortcode,
                company=company,
                title=j.get("title") or "",
                location=location,
                posted_at=j.get("published_on") or "",
                jd=html_to_text(j.get("description") or ""),
            )
        )
    return out


def _smartrecruiters_rows(token: str, items: list) -> list[Posting]:
    out = []
    for j in items:
        if not isinstance(j, dict) or not j.get("id"):
            continue
        place = j.get("location") or {}
        location = loc(place.get("city"), place.get("region"), (place.get("country") or "").upper())
        if place.get("remote") and "remote" not in location.lower():
            location = loc(location, "Remote")
        out.append(
            _posting(
                "smartrecruiters",
                token,
                str(j["id"]),
                company=((j.get("company") or {}).get("name") or token).strip(),
                title=j.get("name") or "",
                location=location,
                posted_at=j.get("releasedDate") or "",
            )
        )
    return out


async def smartrecruiters(http: HttpClient, token: str, opts: SourceOptions) -> list[Posting]:
    base = f"https://api.smartrecruiters.com/v1/companies/{token}/postings?limit={SR_PAGE}"

    async def page(extra: str, offset: int) -> dict:
        return await get_json(http, f"{base}&offset={offset}{extra}")

    first = await page("", 0)
    extra, total = "", int(first.get("totalFound") or 0)
    items = list(first.get("content") or [])
    if total > SR_LARGE_BOARD and opts.large_board_country:
        # A multinational: read only the postings in your country.
        extra = f"&country={opts.large_board_country}"
        first = await page(extra, 0)
        total, items = int(first.get("totalFound") or 0), list(first.get("content") or [])
    offset = SR_PAGE
    while offset < total and offset < SR_PAGE * SR_MAX_PAGES:
        nxt = await page(extra, offset)
        if not nxt.get("content"):
            break
        items += nxt["content"]
        offset += SR_PAGE
    return _smartrecruiters_rows(token, items)


async def recruitee(http: HttpClient, token: str, opts: SourceOptions) -> list[Posting]:
    data = await get_json(http, f"https://{token}.recruitee.com/api/offers/")
    out = []
    for o in data.get("offers") or []:
        if not isinstance(o, dict) or not o.get("slug"):
            continue
        if (o.get("status") or "published") != "published":
            continue
        locations = [
            loc(x.get("city") or x.get("name"), x.get("country"))
            for x in o.get("locations") or []
            if isinstance(x, dict)
        ]
        location = (
            " / ".join(x for x in locations if x)
            or o.get("location")
            or loc(o.get("city"), o.get("country"))
        )
        if o.get("remote") and "remote" not in location.lower():
            location = loc(location, "Remote")
        jd = "\n\n".join(x for x in (o.get("description") or "", o.get("requirements") or "") if x)
        out.append(
            _posting(
                "recruitee",
                token,
                o["slug"],
                external_id=str(o.get("id") or o["slug"]),
                company=(o.get("company_name") or token).strip(),
                title=o.get("title") or "",
                location=location,
                url=o.get("careers_url") or "",
                posted_at=o.get("published_at") or "",
                jd=html_to_text(jd),
            )
        )
    return out


async def breezy(http: HttpClient, token: str, opts: SourceOptions) -> list[Posting]:
    data = await get_json(http, f"https://{token}.breezy.hr/json", expect=list)
    out = []
    for j in data:
        friendly_id = (j or {}).get("friendly_id") or (j or {}).get("id")
        if not friendly_id:
            continue
        place = j.get("location") or {}
        location = place.get("name") or loc(
            place.get("city"), (place.get("country") or {}).get("name")
        )
        if place.get("is_remote") and "remote" not in (location or "").lower():
            location = loc(location, "Remote")
        out.append(
            _posting(
                "breezy",
                token,
                str(friendly_id),
                external_id=str(j.get("id") or friendly_id),
                company=((j.get("company") or {}).get("name") or token).strip(),
                title=j.get("name") or "",
                location=location or "",
                url=j.get("url") or "",
                posted_at=j.get("published_date") or "",
            )
        )
    return out


BoardFetcher = Callable[[HttpClient, str, SourceOptions], Awaitable[list[Posting]]]

BOARD_FETCHERS: dict[str, BoardFetcher] = {
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "workable": workable,
    "smartrecruiters": smartrecruiters,
    "recruitee": recruitee,
    "breezy": breezy,
}
ATS_KINDS = tuple(BOARD_FETCHERS)


# ---- JD fetchers for list-only boards (used by triage in M2) ---------------
JD_TTL = 24 * 3600
_BREEZY_DESC = re.compile(
    r'<div class="description">(.*?)<div class="apply-container"', re.S | re.I
)


async def smartrecruiters_jd(http: HttpClient, token: str, posting_id: str) -> str:
    url = f"https://api.smartrecruiters.com/v1/companies/{token}/postings/{posting_id}"
    sections = ((await get_json(http, url, ttl=JD_TTL)).get("jobAd") or {}).get("sections") or {}
    parts = [
        (sections.get(k) or {}).get("text") or ""
        for k in ("jobDescription", "qualifications", "additionalInformation", "companyDescription")
    ]
    return html_to_text("\n\n".join(p for p in parts if p.strip()))


async def breezy_jd(http: HttpClient, token: str, friendly_id: str) -> str:
    resp = await http.get(APPLY_TEMPLATES["breezy"].format(token=token, id=friendly_id), ttl=JD_TTL)
    match = _BREEZY_DESC.search(resp.text) if resp.status == 200 else None
    return html_to_text(match.group(1)) if match else ""


JD_FETCHERS = {"smartrecruiters": smartrecruiters_jd, "breezy": breezy_jd}
