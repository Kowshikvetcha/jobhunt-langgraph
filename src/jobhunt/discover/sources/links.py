"""Recognising ATS links in text (ported from jh/boards.py and jh/sources.py).

* `extract_board_links(text)` -> {(ats, token)}: every job-board link in a blob
  of text. Used for board discovery: a remote-feed posting whose description
  says "apply at jobs.lever.co/acme" reveals a board worth sweeping.
* `detect_posting(url)` -> (ats, token, job id): which ATS hosts a posting URL,
  so a feed posting can still be applied to through its ATS later (M6).
"""

from __future__ import annotations

import re

# Substrings for a cheap SQL pre-filter before running the regexes.
HOST_HINTS = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "workable.com",
    "smartrecruiters.com",
    "recruitee.com",
    "breezy.hr",
)

# Board links -> (ats, token). Path segments that are not tenant tokens are excluded.
LINK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "greenhouse",
        re.compile(r"greenhouse\.io/embed/job_app\?(?:[^\s\"'<>]*&)?for=([A-Za-z0-9_-]+)", re.I),
    ),
    (
        "greenhouse",
        re.compile(
            r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?!embed\b)([A-Za-z0-9_-]+)", re.I
        ),
    ),
    ("lever", re.compile(r"jobs\.(?:eu\.)?lever\.co/([A-Za-z0-9_.-]+)", re.I)),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)", re.I)),
    ("workable", re.compile(r"apply\.workable\.com/(?!j/|api/)([A-Za-z0-9_-]+)", re.I)),
    (
        "smartrecruiters",
        re.compile(r"(?:jobs|careers)\.smartrecruiters\.com/(?!oneclick)([A-Za-z0-9_-]+)", re.I),
    ),
    # Subdomain tenants: the whole host label, anchored after "//"
    # (so "assets-cdn" is never read as "cdn").
    ("recruitee", re.compile(r"//(?!www\.|api\.|app\.)([a-z0-9][a-z0-9-]*)\.recruitee\.com", re.I)),
    ("breezy", re.compile(r"//(?!www\.|app\.|api\.|assets)([a-z0-9][a-z0-9-]*)\.breezy\.hr", re.I)),
]
NOT_TOKENS = {
    "api", "embed", "j", "jobs", "job", "search", "v1", "v0", "widget", "careers", "apply",
    "oneclick-ui", "sitemap", "robots.txt", "favicon.ico", "static", "assets",
}  # fmt: skip


def extract_board_links(text: str) -> set[tuple[str, str]]:
    """(ats, token) for every board link in a blob of text or URLs."""
    found: set[tuple[str, str]] = set()
    for ats, pattern in LINK_PATTERNS:
        for match in pattern.finditer(text or ""):
            token = match.group(1).strip(".-_%")
            if len(token) >= 2 and token.lower() not in NOT_TOKENS:
                found.add((ats, token))
    return found


# Posting URLs -> (ats, token, job id).
POSTING_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "greenhouse": [
        re.compile(r"job-boards\.greenhouse\.io/(?P<token>[^/]+)/jobs/(?P<jid>\d+)", re.I),
        re.compile(r"boards\.greenhouse\.io/(?P<token>[^/]+)/jobs/(?P<jid>\d+)", re.I),
        re.compile(r"greenhouse\.io/embed/job_app\?for=(?P<token>[^&]+)&token=(?P<jid>\d+)", re.I),
    ],
    "lever": [re.compile(r"jobs\.lever\.co/(?P<token>[^/]+)/(?P<jid>[0-9a-f-]{36})", re.I)],
    "ashby": [re.compile(r"jobs\.ashbyhq\.com/(?P<token>[^/]+)/(?P<jid>[0-9a-f-]{36})", re.I)],
    "workable": [re.compile(r"apply\.workable\.com/(?P<token>[^/]+)/j/(?P<jid>[A-Z0-9]+)", re.I)],
}


def detect_posting(url: str) -> tuple[str, str, str] | None:
    for ats, patterns in POSTING_PATTERNS.items():
        for pattern in patterns:
            if m := pattern.search(url or ""):
                return ats, m.group("token"), m.group("jid")
    return None
