"""What every source returns, and the two ways a source can fail on purpose.

Failure kinds (docs/learn/04-reliability.md):

* `TransientHTTPError` (core/http.py) — 429 / 5xx / timeout. The graph retries it.
* `BoardNotFound` — 404/410: the board does not exist (any more). An *expected*
  outcome: the fetch node turns it into a `not_found` result, no exception
  reaches the graph.
* `SourceError` — any other surprise: 401/403, a payload of the wrong shape.
  Not retried (retrying will not fix it); the node's error handler records it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, NotRequired, TypedDict

from jobhunt.core.http import HttpClient


class Posting(TypedDict):
    """One job posting, normalised. Same shape for every source (old repo: same)."""

    id: str  # "<ats>:<token>:<job id>" for boards, "<feed>:<id>" for feeds
    source: str
    external_id: str
    company: str
    title: str
    location: str
    url: str
    posted_at: str
    jd: str  # plain text; "" when the list endpoint has none (fetched later, M2)
    ats: NotRequired[str | None]  # the ATS hosting the application form, if known
    board_token: NotRequired[str | None]
    ats_job_id: NotRequired[str | None]


@dataclass(frozen=True)
class SourceOptions:
    """Per-run options a source may need (from config/settings.toml [discover])."""

    # SmartRecruiters boards larger than LARGE_BOARD are read for this country
    # only (ISO code, e.g. "in"); "" reads the first pages of every country.
    large_board_country: str = ""


class BoardNotFound(Exception):
    """The board or feed answered 404/410."""


class SourceError(Exception):
    """An unexpected answer that retrying will not fix."""


def loc(*parts: Any) -> str:
    """Join non-empty location parts: loc("Pune", "", "IN") -> "Pune, IN"."""
    return ", ".join(p for p in (str(x or "").strip() for x in parts) if p)


async def get_json(http: HttpClient, url: str, *, expect: type = dict, ttl: float | None = None):
    """GET + parse JSON, mapping every failure to the right exception type."""
    resp = await http.get(url, ttl=ttl)
    if resp.status in (404, 410):
        raise BoardNotFound(f"HTTP {resp.status} from {url}")
    if resp.status != 200:
        raise SourceError(f"HTTP {resp.status} from {url}")
    try:
        data = json.loads(resp.text)
    except ValueError as exc:
        raise SourceError(f"response is not JSON: {url}") from exc
    if not isinstance(data, expect):
        raise SourceError(f"expected a JSON {expect.__name__}, got {type(data).__name__}: {url}")
    return data
