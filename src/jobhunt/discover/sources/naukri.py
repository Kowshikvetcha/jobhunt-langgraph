"""Naukri: search pages read in your logged-in automation Chrome (M7, ADR-035).

Naukri has no public jobs API, and its pages answer a real, logged-in browser
only. So this source is not an HTTP fetcher like the boards and feeds: it reads
search pages in our own tab of your automation Chrome (core/browser.py, attach),
slowly, and opens a posting only to read its full description.

    scan(page, cfg, ...)      search pages -> cards -> postings (saved per page)
    job_page(page)            what a posting page offers: Apply / company site /
                              Applied / closed (shared with apply/channels/naukri.py)

Ported from the old jh/naukri.py (`parse_cards`, `scan`, `job_jd`), with two
fixes found in M7's live read: ages in weeks or months ("3+ weeks ago") were
not read at all (so stale postings got through), and an expired posting
redirects to a search page, which used to be read as its description.

A NEW posting is saved only with its full description. Triage judges a job
once (core/triage_store.py: until your settings change), so a job saved with
just its card's two-line snippet would be judged on that snippet for good —
the M7 live run showed it: most snippet-only jobs fell under the keyword-score
floor. Postings over `max_new_per_run` wait for the next run instead.

LEARN: the page and the database are reached through callables handed in by
the node (discover/nodes.py: scan_site), so this module knows nothing of
LangGraph, and the node reports progress (`beat`) after every page it loads:
the node's idle timeout fires when no page has loaded for a while (chapter 04).
"""

from __future__ import annotations

import asyncio
import datetime as dt
import random
import re
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from typing import Any

from jobhunt.core.settings import NaukriSettings
from jobhunt.discover.sources.base import Posting

HOME = "https://www.naukri.com/"
JOB_ID_RE = re.compile(r"-(\d{6,})(?:[/?#]|$)")
SETTLE_MS = 2500  # search results and postings render client-side after load
MIN_JD = 300  # a saved description shorter than this is a card snippet: read the posting
JD_MAX = 9000
MAX_PAGE_ERRORS = 3  # failed page loads in a row: the site or network is down


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def search_urls(cfg: NaukriSettings) -> list[str]:
    """Your search_urls, or one page per keyword x city, newest postings filtered in."""
    if cfg.search_urls:
        return list(cfg.search_urls)
    params = []
    if cfg.experience:
        params.append(f"experience={cfg.experience}")
    params.append(f"jobAge={cfg.max_age_days}")
    query = "?" + "&".join(params)
    return [f"{HOME}{slug(k)}-jobs-in-{slug(c)}{query}"
            for k in cfg.keywords for c in cfg.cities if slug(k) and slug(c)]  # fmt: skip


def rotate(urls: list[str], day: int) -> list[str]:
    """Start at a different page each day: with pages_per_run < len(urls), every
    page still gets its turn over a few days."""
    if not urls:
        return []
    k = day % len(urls)
    return urls[k:] + urls[:k]


def job_id_from_url(url: str) -> str:
    m = JOB_ID_RE.search(url or "")
    return m.group(1) if m else ""


def is_naukri_url(url: str) -> bool:
    return bool(re.match(r"https?://([^/]*\.)?naukri\.com(/|$|\?)", url or "", re.I))


def parse_age_days(text: str) -> int | None:
    """'Just now' / '5 hours ago' / 'Today' -> 0, '3 days ago' -> 3, '30+ days ago'
    -> 30, '3+ weeks ago' -> 21, '1 month ago' -> 30; anything else -> None."""
    t = (text or "").lower()
    if re.search(r"just now|hour|minute|today|few", t):
        return 0
    for unit, days in (("day", 1), ("week", 7), ("month", 30)):
        if m := re.search(rf"(\d+)\+?\s*{unit}", t):
            return int(m.group(1)) * days
        if re.search(rf"\b(a|an|one)\s+{unit}", t):
            return days
    return None


def page_problem(url: str, text: str) -> str:
    """'' when the page looks normal, else why nothing more should be read now."""
    t = (text or "").lower()
    if "captcha" in t or "are you a robot" in t or "verify you are human" in t:
        return "Naukri shows a bot check (captcha): solve it in the automation Chrome yourself"
    if "nlogin" in (url or "") or (re.search(r"login\s+register", t) and "forgot password" in t):
        return "Naukri shows its login page: log in to Naukri in the automation Chrome"
    return ""


# --------------------------------------------------------------------------
# search result cards (ported jh/naukri.py _CardParser: stdlib only, tolerant)
# --------------------------------------------------------------------------
@dataclass
class Card:
    title: str = ""
    company: str = ""
    exp: str = ""
    loc: str = ""
    sal: str = ""
    age: str = ""
    desc: str = ""
    tags: list[str] = field(default_factory=list)
    href: str = ""


class _CardParser(HTMLParser):
    """A card is a `.srp-jobtuple-wrapper` / `.cust-job-tuple` element; its
    fields are found by tag and class inside it."""

    _VOID = {"br", "img", "input", "hr", "meta", "link", "source", "wbr"}
    _FIELDS = (("title", "a", "title"), ("company", "a", "comp-name"), ("exp", None, "expwdth"),
               ("loc", None, "locwdth"), ("sal", None, "sal"), ("age", None, "job-post-day"),
               ("desc", None, "job-desc"), ("tag", "li", None))  # fmt: skip

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cards: list[Card] = []
        self._cur: Card | None = None
        self._depth = 0
        self._stack: list[str | None] = []

    def _field(self, tag: str, classes: list[str]) -> str | None:
        low = [c.lower() for c in classes]
        for name, t, cls in self._FIELDS:
            if t and tag != t:
                continue
            if cls is None:
                if name == "tag" and any("tag" in c for c in low):
                    return name
                continue
            if any(c == cls or c.startswith(cls) for c in low):
                return name
        return None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if self._cur is None:
            low = " ".join(classes).lower()
            if "srp-jobtuple-wrapper" in low or "cust-job-tuple" in low:
                self._cur, self._depth, self._stack = Card(), 1, []
            return
        if tag in self._VOID:
            return
        self._depth += 1
        name = self._field(tag, classes)
        if name == "title" and a.get("href") and not self._cur.href:
            self._cur.href = a["href"] or ""
        if name == "tag":
            self._cur.tags.append("")
        self._stack.append(name)

    def handle_endtag(self, tag: str) -> None:
        if self._cur is None or tag in self._VOID:
            return
        self._depth -= 1
        if self._stack:
            self._stack.pop()
        if self._depth <= 0:
            self.cards.append(self._cur)
            self._cur = None

    def handle_data(self, data: str) -> None:
        if self._cur is None:
            return
        txt = " ".join(data.split())
        if not txt:
            return
        seen: set[str] = set()
        for name in self._stack:
            if not name or name in seen:
                continue
            seen.add(name)
            if name == "tag":
                self._cur.tags[-1] = (self._cur.tags[-1] + " " + txt).strip()
            else:
                setattr(self._cur, name, (getattr(self._cur, name) + " " + txt).strip())


def parse_cards(html: str, today: dt.date | None = None) -> list[dict[str, Any]]:
    """Search page HTML -> one dict per card with a job id and a title (cards
    without either are dropped, never invented)."""
    p = _CardParser()
    p.feed(html or "")
    p.close()
    today = today or dt.date.today()
    out = []
    for c in p.cards:
        jid = job_id_from_url(c.href)
        if not jid or not c.title:
            continue
        age = parse_age_days(c.age)
        out.append({**asdict(c), "id": f"naukri:{jid}", "external_id": jid,
                    "url": c.href.split("?")[0], "age_days": age,
                    "posted_at": (today - dt.timedelta(days=age)).isoformat()
                    if age is not None else ""})  # fmt: skip
    return out


def describe(card: dict[str, Any], jd: str = "") -> str:
    """The text triage reads: the posting's description (or the card's snippet),
    with the card's experience band, salary and skill tags."""
    parts = [jd or card.get("desc", "")]
    if card.get("exp"):
        parts.append("Experience: " + re.sub(r"\byrs?\b", "years", card["exp"], flags=re.I))
    if card.get("sal") and not re.search(r"not disclosed", card["sal"], re.I):
        parts.append(f"Salary: {card['sal']}")
    if card.get("tags"):
        parts.append("Skills: " + ", ".join(t for t in card["tags"] if t))
    return "\n".join(p for p in parts if p).strip()


def posting(card: dict[str, Any], jd: str = "") -> Posting:
    return Posting(
        id=card["id"], source="naukri", external_id=card["external_id"],
        company=card["company"], title=card["title"], location=card["loc"],
        url=card["url"], posted_at=card["posted_at"], jd=describe(card, jd),
        ats="naukri", board_token=None, ats_job_id=card["external_id"],
    )  # fmt: skip


# --------------------------------------------------------------------------
# a posting page (shared with apply/channels/naukri.py)
# --------------------------------------------------------------------------
JD_SELECTORS = ("section[class*=job-desc-container]", "[class*=dang-inner-html]",
                "[class*=styles_jd-wrapper]", "section[class*=desc]")  # fmt: skip
APPLY = "#apply-button, button:text-is('Apply')"
COMPANY_SITE = "#company-site-button, button:text-is('Apply on company site')"
APPLIED = "#already-applied, span:text-is('Applied')"


async def _visible(page: Any, selector: str) -> bool:
    loc = page.locator(selector)
    for i in range(min(await loc.count(), 4)):
        try:
            if await loc.nth(i).is_visible():
                return True
        except Exception:
            continue
    return False


async def body_text(page: Any) -> str:
    try:
        return await page.inner_text("body", timeout=10_000)
    except Exception:
        return ""


async def job_page(page: Any, job_id: str) -> dict[str, str]:
    """What this posting page offers, from what is on screen now:
    {"state": "apply" | "company_site" | "applied" | "closed" | "unknown",
     "problem": "" or why nothing should be done now (login wall, bot check)}.

    A posting that has expired redirects to a search page: the job id is no
    longer in the URL, and that page's text is NOT this job's description."""
    problem = page_problem(page.url, await body_text(page))
    if problem:
        return {"state": "unknown", "problem": problem}
    if job_id and job_id not in page.url:
        return {"state": "closed", "problem": ""}
    if await _visible(page, APPLIED):
        state = "applied"
    elif await _visible(page, COMPANY_SITE):
        state = "company_site"
    elif await _visible(page, APPLY):
        state = "apply"
    else:
        state = "unknown"
    return {"state": state, "problem": ""}


async def read_jd(page: Any) -> str:
    for sel in JD_SELECTORS:
        loc = page.locator(sel).first
        if await loc.count():
            txt = " ".join((await loc.inner_text()).split())
            if len(txt) > 120:
                return txt[:JD_MAX]
    return ""


async def open_posting(page: Any, url: str, job_id: str) -> tuple[dict[str, str], str]:
    """(job_page(...), description) of one posting."""
    await page.goto(url, wait_until="domcontentloaded")
    await page.wait_for_timeout(SETTLE_MS)
    state = await job_page(page, job_id)
    jd = await read_jd(page) if state["state"] not in ("closed", "unknown") else ""
    return state, jd


# --------------------------------------------------------------------------
# the scan
# --------------------------------------------------------------------------
@dataclass
class ScanStats:
    pages: int = 0  # search pages read
    cards: int = 0  # fresh cards (within max_age_days)
    stale: int = 0  # cards older than max_age_days (not saved)
    opened: int = 0  # postings opened to read their description
    closed: int = 0  # postings that had expired by the time they were opened
    deferred: int = 0  # new postings left for the next run (cap reached, no description)
    seen: int = 0  # postings saved (new or refreshed)
    new: int = 0
    errors: int = 0  # search pages that failed to load
    stopped: str = ""  # why the scan stopped early ("" = it did not)


async def scan(
    page: Any,
    cfg: NaukriSettings,
    *,
    lengths: Callable[[list[str]], Awaitable[dict[str, int]]],
    save: Callable[[list[Posting]], Awaitable[tuple[int, int]]],
    beat: Callable[[], None] = lambda: None,
    progress: Callable[[dict[str, Any]], None] = lambda _: None,
    sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
    rng: Callable[[float, float], float] = random.uniform,
    today: dt.date | None = None,
) -> ScanStats:
    """Read up to pages_per_run search pages; save each page's fresh postings
    before the next page (a scan stopped halfway keeps what it found)."""
    today = today or dt.date.today()
    stats = ScanStats()
    urls = rotate(search_urls(cfg), today.timetuple().tm_yday)[: cfg.pages_per_run]
    done: set[str] = set()
    errors_in_row = 0
    for i, url in enumerate(urls):
        if i:
            await sleep(rng(*cfg.page_delay_seconds))
        try:
            await page.goto(url, wait_until="domcontentloaded")
            await page.wait_for_timeout(SETTLE_MS)
            html, problem = await page.content(), page_problem(page.url, await body_text(page))
        except Exception as exc:
            if re.search(r"closed|disconnected", str(exc), re.I):
                stats.stopped = f"the browser went away: {str(exc).splitlines()[0][:120]}"
                break
            stats.errors += 1
            errors_in_row += 1
            if errors_in_row >= MAX_PAGE_ERRORS:
                stats.stopped = f"{errors_in_row} search pages in a row did not load"
                break
            continue
        beat()  # LEARN: progress for the node's idle timeout
        errors_in_row = 0
        if problem:
            stats.stopped = problem
            break
        stats.pages += 1
        cards = []
        for c in parse_cards(html, today):  # a job listed twice (on any page) counts once
            if c["id"] not in done:
                done.add(c["id"])
                cards.append(c)
        fresh = [c for c in cards if c["age_days"] is None or c["age_days"] <= cfg.max_age_days]
        stats.stale += len(cards) - len(fresh)
        stats.cards += len(fresh)
        known = await lengths([c["id"] for c in fresh])
        batch: list[Posting] = []
        for c in fresh:
            if known.get(c["id"], 0) >= MIN_JD:
                batch.append(posting(c))  # known: refreshed; its saved description stays
                continue
            if stats.opened >= cfg.max_new_per_run:
                stats.deferred += 1
                continue
            await sleep(rng(*cfg.job_delay_seconds))
            try:
                state, jd = await open_posting(page, c["url"], c["external_id"])
            except Exception:
                state, jd = {"state": "unknown", "problem": ""}, ""
            beat()
            stats.opened += 1
            if state["problem"]:
                stats.stopped = state["problem"]
                break
            if state["state"] == "closed":
                stats.closed += 1
            elif jd:
                batch.append(posting(c, jd))
            else:
                stats.deferred += 1  # no description read: not saved (see the docstring)
        if batch:
            seen, new = await save(batch)
            stats.seen += seen
            stats.new += new
        progress({"page": i + 1, "of": len(urls), "cards": len(fresh), "new": stats.new})
        if stats.stopped:
            break
    return stats
