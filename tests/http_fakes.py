"""A fake network for tests: httpx.MockTransport answering from a URL table.

    routes = Routes({"https://x/api": {"jobs": []}, "https://y/api": 404})
    http = fake_http(routes)

A route value is a JSON-able payload (answered with 200), an int status, an
exception instance (raised, e.g. httpx.ConnectError), or a list of those, used
one per call (the last one repeats). Unknown URLs answer 404.
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

import httpx

from jobhunt.core.http import HostThrottle, HttpCache, HttpClient


class Routes:
    def __init__(self, table: dict[str, Any] | None = None) -> None:
        self.table: dict[str, Any] = dict(table or {})
        self.calls: Counter[str] = Counter()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.calls[url] += 1
        answer = self.table.get(url, 404)
        if isinstance(answer, list) and answer and _is_sequence_of_answers(answer):
            answer = answer[min(self.calls[url], len(answer)) - 1]
        if isinstance(answer, BaseException):
            raise answer
        if isinstance(answer, int):
            return httpx.Response(answer, text="")
        if isinstance(answer, str):
            return httpx.Response(200, text=answer)
        return httpx.Response(200, text=json.dumps(answer))


class Seq(list):
    """Marks a route value as "one answer per call": Seq([503, payload])."""


def _is_sequence_of_answers(value: list) -> bool:
    return isinstance(value, Seq)


def fake_http(routes: Routes, *, cache: HttpCache | None = None, ttl: float = 0) -> HttpClient:
    return HttpClient(
        user_agent="jobhunt-tests",
        timeout=5,
        default_ttl=ttl,
        throttle=HostThrottle(0),
        cache=cache,
        transport=httpx.MockTransport(routes),
    )
