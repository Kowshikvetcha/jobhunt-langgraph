"""The browser that fills application forms: one page at a time, behind a lock.

    async with services.browser.page() as page:   # lock -> browser -> our own tab
        await page.goto(...)
                                                  # tab closed, browser closed or
                                                  # detached, lock released

Two modes (`[browser] mode`, ADR-028):

* **launch** (default): a separate Chrome is started for each form and closed
  after it, with a fresh profile. Public ATS forms (Greenhouse) need no login,
  and your own browsers are never touched.
* **attach**: your logged-in *automation* Chrome over CDP (Naukri, M7; every
  form since the first live day, when the throwaway profile drew an emailed
  security code on every Greenhouse submit). We open our OWN tab in its
  existing context (so its cookies apply), never navigate your tabs, and on
  exit close only the tab we opened plus any popups it spawned. Closing a CDP
  connection only detaches; your Chrome keeps running. Not running: started
  with [runner] chrome_command, when you set one (`ensure_chrome`).

A cross-process file lock (ported from the old jh/safety.py) makes sure only
one jobhunt process drives a form at a time: the daily runner, the CLI and the
console can all reach this code. The OS drops the lock if a process dies.

`snapshot()` saves what the page showed (screenshot + HTML) when something goes
wrong, so a layout change can be diagnosed instead of guessed. It never raises.

LEARN: the browser is a *dependency* in the run's context (core/services.py),
like the models: nodes ask for a page, tests hand in a fixture browser whose
pages are served from local HTML (tests/browser_fakes.py). A Playwright page
cannot be checkpointed, so a page never outlives the node that opened it.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import os
import re
import shutil
import socket
import subprocess
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from jobhunt.core.settings import BrowserSettings

SCREENSHOT_TIMEOUT_MS = 10_000


class BrowserBusy(RuntimeError):
    """Another jobhunt process is using the browser."""


class BrowserUnavailable(RuntimeError):
    """No browser could be started or reached."""


# --------------------------------------------------------------------------
# Cross-process lock (ported from jh/safety.py FileLock)
# --------------------------------------------------------------------------
class FileLock:
    """Exclusive, non-blocking OS file lock. The OS releases it if the process dies."""

    def __init__(self, path: Path, what: str = "another jobhunt process") -> None:
        self.path, self.what = Path(path), what
        self._f: Any = None

    def try_acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.path, "a+")  # noqa: SIM115 - held open for the lock's lifetime
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        self._f = f
        return True

    def release(self) -> None:
        f, self._f = self._f, None
        if f is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        f.close()

    async def acquire(self, wait_seconds: float, poll: float = 0.5) -> None:
        """Wait up to `wait_seconds` (async: the event loop keeps running)."""
        deadline = time.monotonic() + wait_seconds
        while not await asyncio.to_thread(self.try_acquire):
            if time.monotonic() >= deadline:
                raise BrowserBusy(f"{self.what} holds {self.path.name}; try again when it is done")
            await asyncio.sleep(poll)


# --------------------------------------------------------------------------
# Your automation Chrome: is it up, and start it if not (moved from runner.py)
# --------------------------------------------------------------------------
def cdp_up(cdp_url: str) -> bool:
    u = urlparse(cdp_url)
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((u.hostname or "127.0.0.1", u.port or 9222)) == 0


async def ensure_chrome(cdp_url: str, cmd: list[str], wait_seconds: float) -> tuple[bool, str]:
    """(ready, why not). Starts it with `cmd` (your Chrome, its own
    --user-data-dir and the debugging port) if needed, and waits for the port."""
    if await asyncio.to_thread(cdp_up, cdp_url):
        return True, ""
    if not cmd:
        return False, "the automation Chrome is not running ([runner] chrome_command is empty)"
    flags = 0
    if os.name == "nt":  # its own process: it keeps running after jobhunt exits
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP

    def start() -> None:
        subprocess.Popen(cmd, creationflags=flags, stdin=subprocess.DEVNULL,  # noqa: S603
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip

    try:
        await asyncio.to_thread(start)
    except OSError as exc:
        return False, f"could not start the automation Chrome: {exc}"
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        if await asyncio.to_thread(cdp_up, cdp_url):
            return True, ""
        await asyncio.sleep(2)
    return False, f"the automation Chrome did not answer at {cdp_url}"


# --------------------------------------------------------------------------
# The provider
# --------------------------------------------------------------------------
class BrowserProvider:
    def __init__(self, settings: BrowserSettings, lock_path: Path, *,
                 chrome_command: list[str] | None = None,
                 chrome_wait_seconds: float = 60.0) -> None:  # fmt: skip
        self.settings = settings
        self.lock = FileLock(lock_path)
        self.chrome_command = list(chrome_command or [])
        self.chrome_wait_seconds = chrome_wait_seconds

    @asynccontextmanager
    async def page(self, *, headless: bool | None = None,
                   attach: bool = False) -> AsyncIterator[Any]:  # fmt: skip
        """One page, behind the lock. `headless` overrides the setting (launch mode):
        live submits run in a visible window by default. `attach=True` always uses
        your logged-in automation Chrome (Naukri needs your session, M7)."""
        from playwright.async_api import async_playwright

        cfg = self.settings
        await self.lock.acquire(cfg.lock_timeout_seconds)
        try:
            async with async_playwright() as pw:
                if attach or cfg.mode == "attach":
                    async with self._attached(pw) as page:
                        yield page
                else:
                    show = cfg.headless if headless is None else headless
                    async with self._launched(pw, show) as page:
                        yield page
        finally:
            # Called directly, not in a thread: an unlock is a microsecond OS
            # call, and an awaited release could itself be cancelled when the
            # node is (an idle timeout, M7), leaving the lock held.
            self.lock.release()

    @asynccontextmanager
    async def _launched(self, pw: Any, headless: bool) -> AsyncIterator[Any]:
        try:
            browser = await pw.chromium.launch(
                channel=self.settings.channel or None, headless=headless
            )
        except Exception as exc:
            raise BrowserUnavailable(f"could not start Chrome: {_first_line(exc)}") from exc
        try:
            context = await browser.new_context(viewport={"width": 1280, "height": 900},
                                                locale="en-US")  # fmt: skip
            page = await context.new_page()
            page.set_default_timeout(15_000)
            page.set_default_navigation_timeout(self.settings.navigation_timeout_seconds * 1000)
            yield page
        finally:
            await browser.close()

    @asynccontextmanager
    async def _attached(self, pw: Any) -> AsyncIterator[Any]:
        url = self.settings.cdp_url
        if self.chrome_command:
            ready, why = await ensure_chrome(url, self.chrome_command, self.chrome_wait_seconds)
            if not ready:
                raise BrowserUnavailable(why)
        try:
            browser = await pw.chromium.connect_over_cdp(url)
        except Exception as exc:
            raise BrowserUnavailable(
                f"no automation Chrome at {url} ({_first_line(exc)}); start it with its own "
                "--user-data-dir and --remote-debugging-port, or use [browser] mode = 'launch'"
            ) from exc
        if not browser.contexts:
            raise BrowserUnavailable(f"the Chrome at {url} has no browser context")
        context = browser.contexts[0]  # the logged-in profile
        own = await context.new_page()  # our tab; the user's tabs are never navigated
        with contextlib.suppress(Exception):
            await own.bring_to_front()  # background tabs are throttled: spurious timeouts
        own.set_default_timeout(15_000)
        own.set_default_navigation_timeout(self.settings.navigation_timeout_seconds * 1000)
        try:
            yield own
        finally:
            for p in list(context.pages):  # our tab and any popup it opened
                try:
                    if p == own or await p.opener() == own:
                        await p.close()
                except Exception:
                    pass
            # leaving async_playwright() drops the CDP connection; Chrome keeps running


def _first_line(exc: BaseException) -> str:
    return (str(exc).strip().splitlines() or [type(exc).__name__])[0][:200]


# --------------------------------------------------------------------------
# Failure snapshots (ported from jh/snapshot.py)
# --------------------------------------------------------------------------
def _slug(text: str, n: int = 60) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text or "x").strip("_")[:n] or "x"


def prune_snapshots(base: Path, keep_days: int, today: dt.date | None = None) -> int:
    """Delete dated snapshot folders older than keep_days. Returns how many were removed."""
    if not base.exists():
        return 0
    cutoff = (today or dt.date.today()) - dt.timedelta(days=keep_days)
    removed = 0
    for d in base.iterdir():
        try:
            if d.is_dir() and dt.date.fromisoformat(d.name) < cutoff:
                shutil.rmtree(d, ignore_errors=True)
                removed += 1
        except ValueError:
            continue
    return removed


async def snapshot(page: Any, base: Path, job_id: str, tag: str, note: str = "",
                   keep_days: int = 14) -> dict[str, str]:  # fmt: skip
    """Save a full-page screenshot and the HTML (with URL and note). Never raises.

    The screenshot goes first: it has a timeout, so a hung renderer fails fast
    and the HTML (which has none) is skipped rather than block the run.
    """
    out: dict[str, str] = {}
    if page is None:
        return out
    try:
        day = base / dt.date.today().isoformat()
        stem = day / f"{_slug(job_id)}_{_slug(tag, 24)}_{dt.datetime.now():%H%M%S}"
        await asyncio.to_thread(day.mkdir, parents=True, exist_ok=True)
        responsive = True
        try:
            await page.screenshot(path=str(stem.with_suffix(".png")), full_page=True,
                                  timeout=SCREENSHOT_TIMEOUT_MS)  # fmt: skip
            out["png"] = str(stem.with_suffix(".png"))
        except Exception as exc:
            responsive = "Timeout" not in str(exc)
        if responsive:
            try:
                html = await page.content()
                header = (f"<!-- jobhunt snapshot\n url: {page.url}\n job: {job_id}\n tag: {tag}\n"
                          f" note: {note[:500].replace('--', '- -')}\n-->\n")  # fmt: skip
                path = stem.with_suffix(".html")
                await asyncio.to_thread(path.write_text, header + html, encoding="utf-8")
                out["html"] = str(path)
            except Exception:
                pass
        await asyncio.to_thread(prune_snapshots, base, keep_days)
    except Exception:
        pass
    return out
