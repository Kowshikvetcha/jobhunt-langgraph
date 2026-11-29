"""M0 spike: async Playwright on Windows, the two ways this project will use it.

1. Attach over CDP to an already-running Chrome (how M6/M7 drive your logged-in
   automation Chrome). Here we start a throwaway headless Chrome on port 9333
   with a temp profile, so your real browser is never touched.
2. Launch a separate headless Chrome and print a PDF (how M5 renders resumes).

Run:  uv run python scripts/spikes/win_playwright_cdp.py
Uses your installed Google Chrome (channel="chrome"); downloads nothing.
"""

from __future__ import annotations

import asyncio
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.async_api import async_playwright

CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9333
FORM = """<form><label for=e>Email</label><input id=e name=email>
<select id=c><option>India</option><option>Remote</option></select></form>"""


def wait_for_port(port: int, timeout: float = 15) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.2)
    raise TimeoutError(f"nothing listening on {port}")


async def attach_over_cdp(profile: Path) -> None:
    # Chrome 136+ ignores --remote-debugging-port on the DEFAULT profile, so an
    # automation Chrome always needs its own --user-data-dir.
    proc = subprocess.Popen(
        [
            str(CHROME),
            f"--remote-debugging-port={PORT}",
            f"--user-data-dir={profile}",
            "--headless=new",
            "--no-first-run",
            "--no-default-browser-check",
            "about:blank",
        ],
    )
    try:
        await asyncio.to_thread(wait_for_port, PORT)
        async with async_playwright() as pw:
            browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
            context = browser.contexts[0]  # the existing (logged-in) profile context
            page = await context.new_page()  # our own tab; never navigate the user's tabs
            await page.set_content(FORM)
            await page.fill("#e", "candidate@example.com")
            await page.select_option("#c", "Remote")
            values = (await page.input_value("#e"), await page.input_value("#c"))
            await page.close()
            await browser.close()  # for CDP-attached browsers this only disconnects
        assert values == ("candidate@example.com", "Remote"), values
        print(f"[ok] CDP attach + fill + read-back: {values}")
    finally:
        proc.terminate()
        proc.wait(timeout=10)


async def render_pdf(out: Path) -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome", headless=True)
        page = await browser.new_page()
        await page.set_content("<h1>Resume</h1><p>PDF render spike</p>")
        await page.pdf(path=str(out), format="A4")
        await browser.close()
    print(f"[ok] headless PDF: {out.stat().st_size} bytes")


async def main() -> None:
    print(f"python {sys.version.split()[0]}, loop = {type(asyncio.get_running_loop()).__name__}")
    with tempfile.TemporaryDirectory() as tmp:
        await attach_over_cdp(Path(tmp) / "profile")
        await render_pdf(Path(tmp) / "spike.pdf")


if __name__ == "__main__":
    asyncio.run(main())
