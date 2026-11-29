"""core/http.py: cache, politeness gap, and which failures are 'transient'."""

from __future__ import annotations

import httpx
import pytest

from jobhunt.core.http import HostThrottle, HttpCache, TransientHTTPError
from tests.http_fakes import Routes, Seq, fake_http

URL = "https://api.example.com/jobs"


async def test_cache_serves_repeat_requests_without_network():
    routes = Routes({URL: {"jobs": [1]}})
    async with fake_http(routes, cache=HttpCache(":memory:", max_age_seconds=60), ttl=60) as http:
        first = await http.get(URL)
        second = await http.get(URL)
    assert (first.status, first.from_cache) == (200, False)
    assert (second.status, second.from_cache) == (200, True)
    assert routes.calls[URL] == 1


async def test_fresh_ignores_cache_but_refreshes_it():
    routes = Routes({URL: {"v": 1}})
    cache = HttpCache(":memory:", max_age_seconds=60)
    async with fake_http(routes, cache=cache, ttl=60) as http:
        await http.get(URL)
        http.fresh = True
        again = await http.get(URL)
    assert not again.from_cache and routes.calls[URL] == 2


async def test_404_is_data_and_cached_but_429_and_5xx_are_transient():
    gone, busy, broken = URL + "/gone", URL + "/busy", URL + "/broken"
    routes = Routes({gone: 404, busy: 429, broken: 503})
    cache = HttpCache(":memory:", max_age_seconds=60)
    async with fake_http(routes, cache=cache, ttl=60) as http:
        assert (await http.get(gone)).status == 404
        assert (await http.get(gone)).from_cache
        for url in (busy, broken):
            with pytest.raises(TransientHTTPError):
                await http.get(url)
            with pytest.raises(TransientHTTPError):  # never cached
                await http.get(url)
    assert routes.calls[busy] == 2


async def test_connection_errors_and_timeouts_are_transient():
    routes = Routes(
        {
            URL: httpx.ConnectError("no route"),
            URL + "/slow": httpx.ReadTimeout("slow"),
        }
    )
    async with fake_http(routes) as http:
        with pytest.raises(TransientHTTPError, match="connection failed"):
            await http.get(URL)
        with pytest.raises(TransientHTTPError, match="timeout"):
            await http.get(URL + "/slow")


async def test_sequence_route_helper():
    routes = Routes({URL: Seq([503, {"ok": True}])})
    async with fake_http(routes) as http:
        with pytest.raises(TransientHTTPError):
            await http.get(URL)
        assert (await http.get(URL)).status == 200


async def test_throttle_spaces_requests_per_host_only():
    now = [0.0]
    slept: list[tuple[str, float]] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(("sleep", seconds))
        now[0] += seconds

    throttle = HostThrottle(1.0, {"fast.example": 0.25}, clock=lambda: now[0], sleep=fake_sleep)
    await throttle.wait("a.example")  # first request: no wait
    await throttle.wait("b.example")  # other host: no wait
    await throttle.wait("a.example")  # same host, 0 s later: wait the full gap
    await throttle.wait("fast.example")
    await throttle.wait("fast.example")
    assert slept == [("sleep", 1.0), ("sleep", 0.25)]
