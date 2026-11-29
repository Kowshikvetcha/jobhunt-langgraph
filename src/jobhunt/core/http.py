"""Async HTTP for every network source: a per-host politeness gap, an SQLite
response cache, and errors that say whether retrying could help.

Ported from the old repo's `jh/sources.py: http_get` (sync urllib, retried
itself in a loop). Two deliberate changes (ADR-010):

* **async** (httpx): dozens of boards on different hosts are fetched at the same
  time on one event loop, instead of one after another.
* **it never retries.** It raises `TransientHTTPError` for 429 / 5xx / timeouts /
  connection failures, and the graph's `RetryPolicy` decides whether and when to
  try again (docs/learn/04-reliability.md). Retries are then configured in one
  place and visible in traces and Studio.

Other statuses (200, 404, 403, ...) are returned as data: the caller decides
what a 404 means (for a job board: "this board no longer exists").
"""

from __future__ import annotations

import asyncio
import math
import sqlite3
import threading
import time
import zlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from jobhunt.core.settings import AppSettings

# Responses worth caching: real content, and "this board does not exist".
CACHEABLE_STATUSES = frozenset({200, 404, 410})


class TransientHTTPError(Exception):
    """A failure that may succeed later: 429, 5xx, timeout, connection error.

    The graph's RetryPolicy lists this class in `retry_on` (discover/graph.py).
    """

    def __init__(self, url: str, reason: str, status: int | None = None) -> None:
        super().__init__(f"{reason} for {url}")
        self.url = url
        self.reason = reason
        self.status = status


@dataclass(frozen=True)
class HttpResponse:
    url: str
    status: int
    text: str
    from_cache: bool = False


class HttpCache:
    """SQLite response cache in its own file (state/http_cache.db).

    Disposable: deleting the file only costs re-fetching. Kept apart from the
    domain database so it can grow, shrink and be deleted freely. Bodies are
    zlib-compressed: job-board JSON shrinks ~8x (a full sweep: ~240 MB -> ~30 MB).
    """

    VERSION = 2  # bump to discard an incompatible cache on open
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS http_cache (
        url        TEXT PRIMARY KEY,
        status     INTEGER NOT NULL,
        body       BLOB NOT NULL,      -- zlib-compressed UTF-8
        fetched_at REAL NOT NULL
    );
    CREATE INDEX IF NOT EXISTS http_cache_age ON http_cache(fetched_at);
    """

    def __init__(self, path: Path | str, *, max_age_seconds: float) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        if self._conn.execute("PRAGMA user_version").fetchone()[0] != self.VERSION:
            self._conn.execute("DROP TABLE IF EXISTS http_cache")
            self._conn.execute(f"PRAGMA user_version={self.VERSION}")
        self._conn.executescript(self.SCHEMA)
        self._lock = threading.Lock()
        # Evict on open so the file cannot grow without bound.
        with self._lock:
            self._conn.execute(
                "DELETE FROM http_cache WHERE fetched_at < ?", (time.time() - max_age_seconds,)
            )
            self._conn.commit()

    def get(self, url: str, ttl: float) -> tuple[int, str] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT status, body, fetched_at FROM http_cache WHERE url = ?", (url,)
            ).fetchone()
        if row is None or time.time() - row[2] > ttl:
            return None
        return int(row[0]), zlib.decompress(row[1]).decode("utf-8")

    def put(self, url: str, status: int, body: str) -> None:
        blob = zlib.compress(body.encode("utf-8"), level=6)
        with self._lock:
            self._conn.execute(
                "INSERT INTO http_cache (url, status, body, fetched_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(url) DO UPDATE SET status = excluded.status, "
                "body = excluded.body, fetched_at = excluded.fetched_at",
                (url, status, blob, time.time()),
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()


class HostThrottle:
    """At most one request *start* per `gap` seconds per host.

    Different hosts never wait for each other, so a fan-out over 90 boards on
    7 ATS hosts runs ~7 requests at a time, each host at a polite pace.
    """

    def __init__(
        self,
        default_gap: float,
        host_gaps: dict[str, float] | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._default = default_gap
        self._gaps = {h.lower(): g for h, g in (host_gaps or {}).items()}
        self._clock = clock
        self._sleep = sleep
        self._locks: dict[str, asyncio.Lock] = {}
        self._last: dict[str, float] = {}

    def gap(self, host: str) -> float:
        return self._gaps.get(host, self._default)

    async def wait(self, host: str) -> None:
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with lock:
            delay = self._last.get(host, -math.inf) + self.gap(host) - self._clock()
            if delay > 0:
                await self._sleep(delay)
            self._last[host] = self._clock()


class HttpClient:
    """`await http.get(url)` -> HttpResponse. Use as `async with HttpClient(...)`."""

    def __init__(
        self,
        *,
        user_agent: str,
        timeout: float,
        default_ttl: float,
        throttle: HostThrottle,
        cache: HttpCache | None = None,
        fresh: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.default_ttl = default_ttl
        self.fresh = fresh  # True: ignore cached responses (still refresh the cache)
        self._throttle = throttle
        self._cache = cache
        self._client = httpx.AsyncClient(
            headers={
                "User-Agent": user_agent,
                "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
            timeout=httpx.Timeout(timeout),
            follow_redirects=True,
            transport=transport,  # tests pass httpx.MockTransport
        )

    @classmethod
    def from_settings(
        cls,
        settings: AppSettings,
        *,
        fresh: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
        cache: HttpCache | None = None,
    ) -> HttpClient:
        ttl = settings.discover.cache_hours * 3600
        if cache is None and ttl > 0:
            cache = HttpCache(settings.paths.http_cache_db, max_age_seconds=max(ttl, 86400))
        return cls(
            user_agent=settings.http.user_agent,
            timeout=settings.http.timeout_seconds,
            default_ttl=ttl,
            throttle=HostThrottle(settings.http.min_gap_seconds, settings.http.host_gap_seconds),
            cache=cache,
            fresh=fresh,
            transport=transport,
        )

    async def get(self, url: str, *, ttl: float | None = None) -> HttpResponse:
        ttl = self.default_ttl if ttl is None else ttl
        use_cache = self._cache is not None and ttl > 0
        if use_cache and not self.fresh:
            # SQLite is blocking I/O: keep it off the event loop (ADR-005).
            hit = await asyncio.to_thread(self._cache.get, url, ttl)
            if hit is not None:
                return HttpResponse(url, hit[0], hit[1], from_cache=True)

        await self._throttle.wait(urlsplit(url).hostname or "")
        try:
            response = await self._client.get(url)
        except httpx.TimeoutException as exc:
            raise TransientHTTPError(url, "timeout") from exc
        except httpx.TransportError as exc:
            raise TransientHTTPError(url, f"connection failed ({type(exc).__name__})") from exc

        status = response.status_code
        if status == 429 or status >= 500:
            raise TransientHTTPError(url, f"HTTP {status}", status)
        text = response.text
        if use_cache and status in CACHEABLE_STATUSES:
            await asyncio.to_thread(self._cache.put, url, status, text)
        return HttpResponse(url, status, text)

    async def aclose(self) -> None:
        await self._client.aclose()
        if self._cache is not None:
            self._cache.close()

    async def __aenter__(self) -> HttpClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()
