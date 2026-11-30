"""Markdown résumé -> HTML -> PDF with a headless browser (ported from the old
scripts/render_resume.py, now with async Playwright instead of a Chrome subprocess).

Single column, real text, standard headings: parses cleanly in applicant
tracking systems. If the normal layout spills onto another page, a tighter
layout is tried and kept only when it saves a page (a near-empty last page
looks careless; a résumé that really needs two pages keeps normal spacing).

LEARN: this is NOT the browser M6 drives. PDFs come from a separate, headless
browser launched for the job and closed after it — no lock, no logged-in
profile, nothing shared with the automation Chrome (ADR-025).
"""

from __future__ import annotations

import asyncio
import html
import re
from pathlib import Path

LAYOUTS = {
    "normal": dict(margin=("15mm", "14mm"), font="10.5pt", lh="1.35", h1="17pt", h2="12pt",
                   h2m="12px 0 5px 0", h3="11pt", h3m="8px 0 2px 0"),
    "compact": dict(margin=("11mm", "12mm"), font="10pt", lh="1.25", h1="16pt", h2="11.5pt",
                    h2m="8px 0 4px 0", h3="10.5pt", h3m="5px 0 1px 0"),
}  # fmt: skip


def _inline(text: str) -> str:
    """Escape, then the two inline marks a résumé uses: **bold** and [label](http link)."""
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>',
        text,
    )


def md_to_html(md: str) -> str:
    out: list[str] = []
    in_list = False
    for raw in md.splitlines():
        line = raw.rstrip()
        tag = None
        for prefix, name in (("### ", "h3"), ("## ", "h2"), ("# ", "h1")):
            if line.startswith(prefix):
                tag, line = name, line[len(prefix) :]
                break
        if line.startswith("- ") and tag is None:
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{_inline(line[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if tag:
            out.append(f"<{tag}>{_inline(line)}</{tag}>")
        elif line.strip():
            out.append(f"<p>{_inline(line)}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def page_html(body: str, layout: str = "normal") -> str:
    L = LAYOUTS[layout]
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  body {{ font-family: Arial, Helvetica, sans-serif; font-size: {L["font"]}; color: #111;
         line-height: {L["lh"]}; margin: 0; }}
  h1 {{ font-size: {L["h1"]}; margin: 0 0 3px 0; }}
  h2 {{ font-size: {L["h2"]}; border-bottom: 1px solid #333; padding-bottom: 2px;
        margin: {L["h2m"]}; text-transform: uppercase; letter-spacing: 0.5px; }}
  h3 {{ font-size: {L["h3"]}; margin: {L["h3m"]}; }}
  p {{ margin: 3px 0; }}
  ul {{ margin: 2px 0; padding-left: 18px; }}
  li {{ margin: 1px 0; }}
  a {{ color: #0b5cad; text-decoration: none; }}
</style></head>
<body>{body}</body></html>"""


def page_count(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", pdf)) or 1


async def render_pdf(md: str, out: Path, *, channel: str = "chrome") -> dict[str, object]:
    """Write `out` (A4 PDF). Returns {"pages": n, "layout": "normal" | "compact"}."""
    from playwright.async_api import async_playwright

    body = md_to_html(md)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel=channel or None, headless=True)
        try:
            page = await browser.new_page()

            async def pdf(layout: str) -> bytes:
                vertical, horizontal = LAYOUTS[layout]["margin"]
                await page.set_content(page_html(body, layout), wait_until="load")
                return await page.pdf(
                    format="A4", print_background=True,
                    margin={"top": vertical, "bottom": vertical,
                            "left": horizontal, "right": horizontal},
                )  # fmt: skip

            data, layout = await pdf("normal"), "normal"
            if page_count(data) > 1:
                tight = await pdf("compact")
                if page_count(tight) < page_count(data):
                    data, layout = tight, "compact"
        finally:
            await browser.close()

    def write() -> None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)

    await asyncio.to_thread(write)
    return {"pages": page_count(data), "layout": layout}
