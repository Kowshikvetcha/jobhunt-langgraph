"""A real headless Chrome whose network answers from local files.

    browser = FixtureBrowser({"job-boards.greenhouse.io": FORM_HTML})
    async with browser.page() as page: ...

Same interface as core.browser.BrowserProvider (an async `page()` context
manager), so it is injected through Services exactly like the real one. Every
request is intercepted with `page.route`: a URL containing a key gets that
HTML, anything else is aborted — tests never touch the network, and the code
under test runs unchanged against the real Greenhouse URL.

LEARN: route interception tests the real browser code path (the same clicks,
typing and read-back as on a live form) without a live site that can change or
a submit button that could send anything.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def form_html(extra: str = "", submit_mode: str = "") -> str:
    html = (FIXTURES / "greenhouse_form.html").read_text(encoding="utf-8")
    if submit_mode:
        extra += f"<script>window.SUBMIT_MODE = {submit_mode!r};</script>"
    return html.replace("<!-- EXTRA -->", extra)


class FixtureBrowser:
    def __init__(self, routes: dict[str, str]) -> None:
        self.routes = routes
        self.pages: list[Any] = []  # every page handed out (to inspect afterwards)
        self.submitted: list[bool] = []  # window.__submitted when each page closed
        self.submits: list[int] = []  # how many times Submit was pressed, per page

    @asynccontextmanager
    async def page(self, **_: Any) -> AsyncIterator[Any]:
        from playwright.async_api import async_playwright

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(channel="chrome", headless=True)
            try:
                context = await browser.new_context(viewport={"width": 1280, "height": 900})
                page = await context.new_page()
                page.set_default_timeout(8000)

                async def answer(route: Any) -> None:
                    url = route.request.url
                    for key, html in self.routes.items():
                        if key in url:
                            await route.fulfill(status=200, content_type="text/html", body=html)
                            return
                    await route.abort()

                await page.route("**/*", answer)
                self.pages.append(page)
                yield page
                try:
                    self.submitted.append(bool(await page.evaluate("window.__submitted")))
                    self.submits.append(int(await page.evaluate("window.__submits || 0")))
                except Exception:
                    self.submitted.append(False)
                    self.submits.append(0)
            finally:
                await browser.close()


_CHROME: list[bool] = []  # checked once per test session


async def chrome_available() -> bool:
    from playwright.async_api import async_playwright

    if _CHROME:
        return _CHROME[0]
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(channel="chrome", headless=True)
            await browser.close()
        _CHROME.append(True)
    except Exception:
        _CHROME.append(False)
    return _CHROME[0]


@pytest.fixture
async def need_chrome() -> None:
    if not await chrome_available():
        pytest.skip("no headless Chrome on this machine")
