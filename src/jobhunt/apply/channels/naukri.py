"""Naukri's Apply button and its question drawer (M7, ADR-036).

On Naukri the questions are not known before applying: clicking **Apply**
either applies at once (no questions) or opens a chat drawer that asks the
recruiter's questions one by one, each sent with **Save**; the last Save
applies. So:

* your approval comes BEFORE the Apply click, and the click is recorded first
  (core/attempts.py), because that click may be the application itself;
* in the drawer, an answer may come only from what you approved, rules over
  your facts, or your saved answers (`answer` is handed in by apply/submit.py);
* any other question closes the drawer BEFORE its Save. Naukri then still
  offers "Apply" on the job page (checked live in M7: 9 of 9 drawers the old
  system closed), so nothing was sent; the question goes to you and the thread
  comes back for your approval.

    run_drawer(page, answer, resume=...)  -> DrawerResult (after the Apply click)
    click_apply(page)                      the click itself (caller records it first)
    reread(page, url, job_id)              the job page again: Apply / Applied / ...

Ported from the old jh/naukri.py (`PwDriver.chat_question`, `fill_answer`,
`click_save`, `apply_direct`), with its stale-read race fixed: after a Save the
next question is the first NEW recruiter message, not whatever message is last
on screen (the old loop could read the question it had just answered).

The drawer's markup (from the old repo's saved pages and Naukri's own CSS):
    [id$=ChatbotContainer]          the drawer
      li.botItem .botMsg            a recruiter message (the greeting, then questions)
      li.userItem .userMsg          your answer, once sent
      div.textArea[contenteditable] the text box
      .singleselect-radiobutton-container input[type=radio] + label   one choice
      .multicheckboxes-container input[type=checkbox] + label         several
      .chatbot_Chips .chatbot_Chip  quick-reply chips (one choice)
      input[type=file].chatbot_Uploader                                a file
      .sendMsgbtn_container         Save (its wrapper takes the clicks)
      .crossIcon                    close
"""

from __future__ import annotations

import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from jobhunt.discover.sources.naukri import APPLY, SETTLE_MS, body_text, job_page

PANEL = '[id$="ChatbotContainer"]'
SUCCESS_RE = re.compile(r'Applied to\s+["“]([^"”]+)["”]')
GREETING_RE = re.compile(r"thank you for showing interest|kindly answer all", re.I)
# the résumé-upload step; word-bounded so "years of OpenCV" is not one
RESUME_STEP_RE = re.compile(
    r"\b(?:upload|attach|share)\s+(?:your\s+)?(?:updated\s+)?(?:resume|cv)\b", re.I
)
POLL_MS = 300
UPLOAD_SETTLE_MS = 1500

Kind = Literal["text", "select", "multiselect", "file"]


@dataclass
class DrawerQuestion:
    label: str
    kind: Kind
    options: list[str] = field(default_factory=list)
    optional: bool = False  # Naukri offers "Skip this question"


# What answers a drawer question: (value, where it came from), or (None, why not).
Answerer = Callable[[DrawerQuestion], Awaitable[tuple[Any, str]]]


@dataclass
class DrawerResult:
    # applied: Naukri said so. stopped: the drawer was closed BEFORE a Save
    # (a question nothing may answer, an answer that did not land, too many
    # questions). unclear: something else after the click (the caller checks
    # the page, and asks you if that does not settle it).
    outcome: Literal["applied", "stopped", "unclear"]
    evidence: str = ""
    steps: list[dict[str, Any]] = field(default_factory=list)
    stopped_at: dict[str, Any] | None = None  # the question it stopped at, for you


def norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", (s or "").casefold()).split())


# --------------------------------------------------------------------------
# reading the drawer
# --------------------------------------------------------------------------
READ_JS = """(panelSel) => {
  const panel = document.querySelector(panelSel);
  if (!panel) return null;
  const vis = e => !!e && e.offsetParent !== null;
  const text = e => (e.innerText || '').replace(/\\s+/g, ' ').trim();
  const bots = [...panel.querySelectorAll('li.botItem .botMsg')].map(text).filter(Boolean);
  const lastOf = sel => { const all = [...panel.querySelectorAll(sel)].filter(vis); return all[all.length - 1]; };
  const labelFor = i => {
    if (i.id) { const l = panel.querySelector(`label[for="${CSS.escape(i.id)}"]`); if (l) return text(l); }
    const s = i.nextElementSibling; return s && s.tagName === 'LABEL' ? text(s) : (i.value || '');
  };
  let kind = null, options = [];
  const radios = lastOf('.singleselect-radiobutton-container');
  const checks = lastOf('.multicheckboxes-container');
  const chips = lastOf('.chatbot_Chips');
  if (radios) { kind = 'select'; options = [...radios.querySelectorAll('input[type=radio]')].map(labelFor); }
  else if (checks) { kind = 'multiselect'; options = [...checks.querySelectorAll('input[type=checkbox]')].map(labelFor); }
  else if (chips) { kind = 'chips'; options = [...chips.querySelectorAll('.chatbot_Chip')].filter(vis).map(text); }
  const box = panel.querySelector('div.textArea[contenteditable]');
  if (!kind && vis(box)) kind = 'text';
  const skip = [...panel.querySelectorAll('*')].some(e => vis(e) && e.children.length === 0
                                                   && /^skip this question$/i.test(text(e)));
  return {bots, kind, options: options.filter(Boolean), skip,
          uploader: !!panel.querySelector('input[type=file]')};
}"""  # noqa: E501


async def read_drawer(page: Any) -> dict[str, Any] | None:
    try:
        return await page.evaluate(READ_JS, PANEL)
    except Exception:
        return None


async def success_text(page: Any) -> str:
    m = SUCCESS_RE.search(await body_text(page))
    return m.group(0) if m else ""


async def wait_next(page: Any, seen: int, wait_s: float) -> tuple[str, Any]:
    """After the Apply click or a Save: ("applied", evidence) | ("question",
    drawer) for the first NEW recruiter question | ("nothing", "").

    LEARN: the fix for the old stale-read race. `seen` is how many recruiter
    messages were on screen when we answered; only a message beyond them is
    the next question, and only once it has stayed the same for one poll (the
    drawer renders the greeting first, then the question).
    """
    deadline = time.monotonic() + wait_s
    last_key, stable = None, 0
    while time.monotonic() < deadline:
        if evidence := await success_text(page):
            return "applied", evidence
        d = await read_drawer(page)
        if d and len(d["bots"]) > seen and not GREETING_RE.search(d["bots"][-1]):
            key = (len(d["bots"]), d["bots"][-1], d["kind"], tuple(d["options"]), d["skip"])
            stable = stable + 1 if key == last_key else 0
            # the same question and the same widget for two polls: fully rendered
            if stable >= 2 and (d["kind"] or RESUME_STEP_RE.search(d["bots"][-1])):
                return "question", d
            last_key = key
        await page.wait_for_timeout(POLL_MS)
    return "nothing", ""


# --------------------------------------------------------------------------
# writing to the drawer
# --------------------------------------------------------------------------
async def _click_option(page: Any, kind: str, option: str) -> None:
    panel = page.locator(PANEL)
    if kind == "chips":
        await panel.locator(".chatbot_Chip").filter(has_text=re.compile(
            rf"^\s*{re.escape(option)}\s*$")).last.click()  # fmt: skip
        return
    box = {"select": ".singleselect-radiobutton-container"}.get(kind, ".multicheckboxes-container")
    label = panel.locator(f"{box} label").filter(has_text=re.compile(
        rf"^\s*{re.escape(option)}\s*$")).last  # fmt: skip
    await label.click()


CHECKED_JS = """(panelSel) => {
  const panel = document.querySelector(panelSel);
  if (!panel) return [];
  const text = e => (e.innerText || '').replace(/\\s+/g, ' ').trim();
  return [...panel.querySelectorAll('input[type=radio]:checked, input[type=checkbox]:checked')].map(i => {
    if (i.id) { const l = panel.querySelector(`label[for="${CSS.escape(i.id)}"]`); if (l) return text(l); }
    const s = i.nextElementSibling; return s ? text(s) : (i.value || '');
  });
}"""  # noqa: E501


async def write(page: Any, d: dict[str, Any], value: Any) -> str:
    """Put the answer in the drawer; return what the drawer holds afterwards."""
    kind = d["kind"]
    if kind == "text":
        box = page.locator(PANEL).locator("div.textArea").first
        await box.click()
        try:
            await box.fill(str(value))  # Playwright fills contenteditable too
        except Exception:
            await page.keyboard.type(str(value))
        return " ".join((await box.inner_text()).split())
    if kind == "chips":  # a chip may send at once: there is nothing to read back
        await _click_option(page, kind, str(value))
        return str(value)
    values = value if isinstance(value, list) else [value]
    for v in values:
        await _click_option(page, kind, str(v))
    checked = await page.evaluate(CHECKED_JS, PANEL)
    return "; ".join(checked)


def landed(kind: str, value: Any, got: str) -> bool:
    if kind == "multiselect":
        want = {norm(v) for v in (value if isinstance(value, list) else [value])}
        return want == {norm(g) for g in got.split(";") if g.strip()}
    return norm(str(value)) == norm(got)


async def click_save(page: Any) -> None:
    """Naukri's Save is a div whose wrapper intercepts pointer events: click the
    wrapper (forced if needed), as the old repo learned the hard way."""
    panel = page.locator(PANEL)
    for sel in ("div.sendMsgbtn_container", "div.sendMsg", "button:text-is('Save')"):
        loc = panel.locator(sel).first
        if await loc.count():
            try:
                await loc.click(timeout=8000)
            except Exception:
                await loc.click(force=True)
            return
    raise RuntimeError("the drawer has no Save button")


async def click_skip(page: Any) -> None:
    await page.locator(PANEL).get_by_text("Skip this question", exact=False).first.click()


async def close_drawer(page: Any) -> None:
    """Close without sending: the cross, else Escape."""
    try:
        cross = page.locator(PANEL).locator(".crossIcon").first
        if await cross.count():
            await cross.click(timeout=5000)
            return
    except Exception:
        pass
    await page.keyboard.press("Escape")


async def click_apply(page: Any) -> None:
    await page.locator(APPLY).first.click(timeout=10_000)


async def reread(page: Any, url: str, job_id: str) -> dict[str, str]:
    """The job page again, fresh: what does Naukri offer now?"""
    await page.goto(url, wait_until="domcontentloaded")
    await page.wait_for_timeout(SETTLE_MS)
    return await job_page(page, job_id)


# --------------------------------------------------------------------------
# the drawer, question by question
# --------------------------------------------------------------------------
def _stopped(steps: list, why: str, q: DrawerQuestion | None = None,
             ask: bool = False) -> DrawerResult:  # fmt: skip
    """`ask`: the stop is a question nothing may answer: it goes to you. Any
    other stop (an answer that did not land, too many questions) is a page
    surprise: nothing was sent, and the job can be tried again later."""
    at = None
    if q is not None:
        at = {"label": q.label, "kind": q.kind, "options": q.options,
              "optional": q.optional, "why": why, "ask": ask}  # fmt: skip
    return DrawerResult("stopped", why, steps, at)


async def run_drawer(page: Any, answer: Answerer, *, resume: Path | None,
                     max_steps: int, wait_s: float) -> DrawerResult:  # fmt: skip
    """Everything after the Apply click: answer each question or stop BEFORE
    its Save. Never raises for a page surprise: it stops, or says "unclear"."""
    steps: list[dict[str, Any]] = []
    seen = 0
    for n in range(max_steps + 1):
        what, d = await wait_next(page, seen, wait_s)
        if what == "applied":
            return DrawerResult("applied", d, steps)
        if what == "nothing":
            why = ("no drawer and no 'Applied to' message after Apply" if n == 0
                   else "no next question and no 'Applied to' message after Save")  # fmt: skip
            return DrawerResult("unclear", why, steps)
        label = d["bots"][-1]
        if n == max_steps:
            await close_drawer(page)
            return _stopped(steps, f"more than {max_steps} questions")

        # The résumé step: the tailored PDF you approved.
        if RESUME_STEP_RE.search(label):
            q = DrawerQuestion(label, "file", optional=d["skip"])
            if not d["uploader"] or resume is None:
                await close_drawer(page)
                return _stopped(steps, "a résumé upload the drawer cannot take", q)
            await page.locator(PANEL).locator("input[type=file]").first.set_input_files(str(resume))
            await page.wait_for_timeout(UPLOAD_SETTLE_MS)
            steps.append({"question": label, "answer": resume.name, "source": "tailored résumé"})
            await click_save(page)
            seen = len(d["bots"])
            continue

        kind: Kind = "multiselect" if d["kind"] == "multiselect" else (
            "select" if d["kind"] in ("select", "chips") else "text")  # fmt: skip
        q = DrawerQuestion(label, kind, d["options"], optional=d["skip"])
        value, source = await answer(q)
        if value is None or value == "" or value == []:
            if q.optional:
                await click_skip(page)
                steps.append({"question": label, "answer": None, "source": f"skipped: {source}"})
                seen = len(d["bots"])
                continue
            await close_drawer(page)
            return _stopped(steps, source, q, ask=True)
        got = await write(page, d, value)
        if not landed(d["kind"], value, got):
            await close_drawer(page)
            return _stopped(steps, f"the answer did not land (wanted {value!r}, the drawer "
                                      f"holds {got!r})", q)  # fmt: skip
        steps.append({"question": label, "answer": value, "source": source})
        if d["kind"] != "chips":  # a chip sends itself
            await click_save(page)
        seen = len(d["bots"])
    return DrawerResult("unclear", "the drawer did not end", steps)
