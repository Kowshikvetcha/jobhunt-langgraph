"""M0 spike: can the web console (FastAPI under uvicorn) drive async Playwright
in the same process on Windows?

Playwright starts the browser as a subprocess, which on Windows needs the
Proactor event loop. uvicorn's reload/multi-worker modes have historically
switched Windows to the Selector loop. This spike runs uvicorn programmatically
WITHOUT reload and checks the loop type and a real browser launch from a request.

Run:  uv run python scripts/spikes/win_uvicorn_playwright.py
"""

from __future__ import annotations

import asyncio

import httpx
import uvicorn
from fastapi import FastAPI
from playwright.async_api import async_playwright

app = FastAPI()


@app.get("/probe")
async def probe() -> dict:
    loop = type(asyncio.get_running_loop()).__name__
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome", headless=True)
        page = await browser.new_page()
        await page.set_content("<title>console-ok</title>")
        title = await page.title()
        await browser.close()
    return {"loop": loop, "title": title}


async def main() -> None:
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8799, log_level="warning"))
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.05)
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get("http://127.0.0.1:8799/probe")
    server.should_exit = True
    await task
    print(f"[{'ok' if resp.status_code == 200 else 'FAIL'}] {resp.status_code} {resp.json()}")


if __name__ == "__main__":
    asyncio.run(main())
