"""Which sources to fetch: the boards file, feeds, and new-board candidates.

Plain functions, no LangGraph: the nodes in nodes.py call them.
"""

from __future__ import annotations

import json
from collections import defaultdict
from itertools import chain, zip_longest
from pathlib import Path

from jobhunt.core.jobs import JobsRepo, token_norm
from jobhunt.discover.sources import (
    BOARD_FETCHERS,
    FEED_FETCHERS,
    HOST_HINTS,
    extract_board_links,
)
from jobhunt.discover.state import Source


class BoardsFileError(ValueError):
    pass


def load_boards_file(path: Path) -> dict[str, list[str]]:
    """data/boards.json -> {"greenhouse": ["acme", ...], ...}. Missing file -> {}.

    Keys starting with "_" are comments. Unknown ATS names are an error, so a
    typo ("greenhose") is reported instead of silently sweeping nothing.
    """
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise BoardsFileError(f"{path.name} is not valid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise BoardsFileError(f"{path.name} must be a JSON object of lists")
    out: dict[str, list[str]] = {}
    for ats, tokens in raw.items():
        if ats.startswith("_"):
            continue
        if ats not in BOARD_FETCHERS:
            known = ", ".join(BOARD_FETCHERS)
            raise BoardsFileError(f"{path.name}: unknown ATS {ats!r} (known: {known})")
        if not isinstance(tokens, list) or not all(isinstance(t, str) for t in tokens):
            raise BoardsFileError(f"{path.name}: {ats!r} must be a list of board names")
        out[ats] = [t.strip() for t in tokens if t.strip()]
    return out


def board_source(ats: str, token: str, origin: str, found_in: str | None = None) -> Source:
    source: Source = {
        "id": f"{ats}:{token}",
        "kind": "board",
        "name": ats,
        "token": token,
        "origin": origin,  # type: ignore[typeddict-item]
    }
    if found_in:
        source["found_in"] = found_in
    return source


def feed_source(name: str) -> Source:
    return {"id": f"feed:{name}", "kind": "feed", "name": name, "origin": "feed"}


def site_source(name: str) -> Source:
    """A site read in your browser, not over HTTP (Naukri, M7)."""
    return {"id": f"site:{name}", "kind": "site", "name": name, "origin": "site"}


def plan(
    repo: JobsRepo,
    boards_file: Path,
    feeds: list[str],
    *,
    include_feeds: bool = True,
    sites: list[str] | None = None,
    only: list[str] | None = None,
) -> list[Source]:
    """Sync the curated boards into the registry and list everything to fetch.
    `sites`: the sites switched on in settings (["naukri"] when [naukri] enabled)."""
    repo.sync_curated(load_boards_file(boards_file))
    sources = [
        board_source(b["ats"], b["token"], b["origin"])
        for b in repo.active_boards()
        if b["ats"] in BOARD_FETCHERS
    ]
    if include_feeds:
        sources += [feed_source(f) for f in feeds if f in FEED_FETCHERS]
    sources += [site_source(name) for name in sites or []]
    if only:
        wanted = {s.lower() for s in only}
        sources = [s for s in sources if s["id"].lower() in wanted]
    return interleave(sources)


def interleave(sources: list[Source]) -> list[Source]:
    """Round-robin by ATS/feed: [gh1, gh2, lv1] -> [gh1, lv1, gh2].

    Tasks start roughly in this order, so the max_concurrency slots are spread
    over many hosts instead of all queueing behind one host's politeness gap.
    """
    groups: dict[str, list[Source]] = defaultdict(list)
    for s in sources:
        groups[s["name"]].append(s)
    rows = zip_longest(*groups.values())
    return [s for s in chain.from_iterable(rows) if s is not None]


def find_candidates(
    repo: JobsRepo, run_id: str, *, reject_retry_days: int, limit: int
) -> list[Source]:
    """New boards linked from jobs first seen in this run, not yet known."""
    known = repo.known_board_keys(reject_retry_days=reject_retry_days)
    found: dict[tuple[str, str], Source] = {}
    for job_id, text in repo.new_job_texts(run_id, HOST_HINTS):
        for ats, token in sorted(extract_board_links(text)):
            key = (ats, token_norm(token))
            if ats in BOARD_FETCHERS and key not in known and key not in found:
                found[key] = board_source(ats, token, "candidate", found_in=job_id)
    return [found[k] for k in sorted(found)][:limit]
