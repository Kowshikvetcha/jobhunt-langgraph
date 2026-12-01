"""Filling a Greenhouse application form — and proving what it holds (dry run).

Ported from the old pipeline (jh/apply.py: _pick, _pick_location, _verify...)
to async Playwright, against the form as Greenhouse renders it today
(job-boards.greenhouse.io, checked on live postings in M6a):

    text / textarea   <input id="question_123">        fill, read the value back
    select            react-select: <input id="question_123" role="combobox">
                      inside div.select__control        open, filter, click the option,
                                                        read .select__single-value
    multiselect       checkboxes name="question_123[]", or a react-select with
                      id="question_123[]"               check / pick each, read back
    phone             a "Country" react-select (#country) + <input id="phone" type="tel">
    location          react-select #candidate-location with geocoded suggestions
    file              <input type="file" id="resume">   set the file, read its name back
    EEO (compliance)  react-selects #gender, #veteran_status, ...

Rules (ADR-029):
* Fill only from the plan (your approved answers); never type anything else.
* A fill call proves nothing: every field is READ BACK, and anything that
  cannot be read back counts as wrong (the old _verify skipped on errors).
* After filling, scan the page for required fields the plan did not cover.
* Never click submit. M6a stops here; M6b adds the guarded submit.
"""

from __future__ import annotations

import asyncio
import contextlib
import re
from pathlib import Path
from typing import Any, Literal, NotRequired
from urllib.parse import urlparse

from typing_extensions import TypedDict

from jobhunt.answers.resolvers import match_option, norm_label

FORM_URL = "https://job-boards.greenhouse.io/embed/job_app?for={token}&token={job_id}"
OPTION_SEL = '[role="option"]:not(.iti__country):not([id^="iti-"])'
SETTLE_MS = 200  # after committing an option, let React re-render
UPLOAD_SETTLE_MS = 1500  # Greenhouse uploads the file and shows its name
# Before reading back: let late re-renders and validation run, so a value the
# page drops shortly after typing is caught rather than read in passing.
READBACK_SETTLE_MS = 500
NETWORK_IDLE_MS = 8000  # before filling: the page's scripts have loaded
RETRY_AFTER_MS = 1000  # then one more try for each field that failed


class FieldPlan(TypedDict):
    id: str  # Greenhouse field name = the control's id ("first_name", "question_123")
    label: str
    kind: Literal["text", "textarea", "select", "multiselect", "file", "phone", "location", "date"]
    value: Any  # str, list[str] (multiselect) or a file path
    required: bool
    voluntary: bool  # self-identification the form does not require: failure = warning
    source: NotRequired[str]  # where the answer came from ("facts:identity.phone", ...)


class FieldResult(TypedDict):
    id: str
    label: str
    wanted: str
    got: str
    ok: bool
    note: str


def form_url(token: str, job_id: str) -> str:
    """The Greenhouse-hosted form, never the board's absolute_url (which for some
    boards is the company's own site, where none of these locators apply)."""
    return FORM_URL.format(token=token, job_id=job_id)


def on_greenhouse(url: str) -> bool:
    host = (urlparse(url or "").hostname or "").lower()
    return host == "greenhouse.io" or host.endswith(".greenhouse.io")


# --------------------------------------------------------------------------
# Comparing what the page holds with what was wanted
# --------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\r\n", "\n")).strip()


def value_matches(got: str, want: str, *, calling_code: str = "") -> bool:
    """Exact (normalised) match, or the one rendering Greenhouse is known to use
    for a committed country: its calling code ("+91" for India)."""
    g, w = norm_label(got), norm_label(want)
    if not g:
        return False
    if g == w:
        return True
    digits = re.sub(r"\D", "", got)
    return (
        bool(calling_code)
        and digits == calling_code
        and re.fullmatch(r"\+?\s*\d{1,3}", got.strip()) is not None
    )


def text_matches(got: str, want: str) -> bool:
    return _norm(got) == _norm(want)


def phone_matches(got: str, want: str) -> bool:
    """The tel input may reformat ("98765 43210" -> "098765 43210"); the digits must survive."""
    g, w = re.sub(r"\D", "", got), re.sub(r"\D", "", want)
    return bool(w) and len(w) >= 6 and g.endswith(w[-10:])


# --------------------------------------------------------------------------
# Locating controls
# --------------------------------------------------------------------------
def _control_selectors(name: str) -> list[str]:
    # a multi-value react-select renders its input with id "{name}[]"
    return [f'[id="{name}"]', f'[id="{name}[]"]', f'[name="{name}[]"]', f'[name="{name}"]']


async def find_control(page: Any, name: str) -> str | None:
    for sel in _control_selectors(name):
        try:
            if await page.locator(sel).count():
                return sel
        except Exception:
            continue
    return None


_CHECKBOX_LABEL_JS = """(e) => {
  let t = '';
  if (e.id) { const l = document.querySelector(`label[for="${CSS.escape(e.id)}"]`); if (l) t = l.innerText || ''; }
  if (!t.trim()) { const l = e.closest('label'); if (l) t = l.innerText || ''; }
  if (!t.trim()) t = e.getAttribute('aria-label') || '';
  if (!t.trim()) t = e.value || '';
  return t.trim();
}"""  # noqa: E501


async def _checkbox_group(page: Any, name: str) -> Any | None:
    for sel in (
        f'input[type="checkbox"][name="{name}[]"]',
        f'input[type="checkbox"][name="{name}"]',
    ):
        loc = page.locator(sel)
        if await loc.count():
            return loc
    return None


async def checkbox_states(page: Any, name: str) -> list[tuple[str, bool]] | None:
    """[(label, checked)] per box of a checkbox field; None when it is not one."""
    loc = await _checkbox_group(page, name)
    if loc is None:
        return None
    out = []
    for i in range(min(await loc.count(), 60)):
        box = loc.nth(i)
        label = (await box.evaluate(_CHECKBOX_LABEL_JS) or "").strip()
        out.append((label, bool(await box.is_checked())))
    return out


_SELECT_TEXT_JS = """(sels) => {
  let el = null;
  for (const s of sels) { el = document.querySelector(s); if (el) break; }
  if (!el) return null;
  if (el.tagName === 'SELECT') return el.selectedIndex >= 0 ? el.options[el.selectedIndex].text : '';
  let root = el.closest('[class*="select__container"]') || el.closest('[class*="select-shell"]');
  if (!root) root = el.parentElement ? el.parentElement.parentElement : null;
  if (!root) return '';
  const vals = [...root.querySelectorAll('[class*="single-value"], [class*="singleValue"], [class*="multi-value__label"], [class*="multiValue"] > div:first-child')];
  return vals.map(v => (v.innerText || '').trim()).filter(Boolean).join('; ');
}"""  # noqa: E501


async def select_text(page: Any, name: str) -> str | None:
    """The committed value(s) of a select-like field; checked labels for a
    checkbox group. None when the control is not on the page."""
    states = await checkbox_states(page, name)
    if states is not None:
        return "; ".join(label for label, checked in states if checked)
    found = await find_control(page, name)
    if found is None:
        return None
    got = await page.evaluate(_SELECT_TEXT_JS, [found])
    return got.strip() if isinstance(got, str) else None


# --------------------------------------------------------------------------
# Committing values
# --------------------------------------------------------------------------
async def _visible_options(page: Any) -> list[tuple[str, Any]]:
    opts = page.locator(OPTION_SEL)
    out = []
    for i in range(min(await opts.count(), 80)):
        o = opts.nth(i)
        try:
            if await o.is_visible():
                out.append(((await o.inner_text() or "").strip(), o))
        except Exception:
            continue
    return out


def place_score(option: str, wanted: str) -> int | None:
    """Is this geocode suggestion the wanted place? None if not; else how many of
    the wanted state/country parts it names (higher = better).

    The suggestion must BE the city ("Pune" or "Pune, ...") — "Pune Heights"
    or "New Pune" is another place, however close the spelling."""
    parts = [p.strip().lower() for p in (wanted or "").split(",") if p.strip()]
    o = re.sub(r"\s+", " ", (option or "").strip().lower())
    if not parts or not (o == parts[0] or o.startswith(parts[0] + ",")):
        return None
    return sum(1 for p in parts[1:] if re.search(rf"\b{re.escape(p)}\b", o))


async def _wait_option(
    page: Any, want: str, *, place: bool = False, timeout_ms: int | None = None
) -> Any:
    """Poll for the option matching `want`: menus and geocode suggestions load
    asynchronously. Strict: match_option rules, never a substring. `place`
    (the city field): the best suggestion by place_score.

    Gives up `timeout_ms` after opening, or shortly after options appear and
    none of them match (a long wait would not change a menu that is there)."""
    grace = 2000 if place else 1000
    # geocode suggestions come from a server; a select's menu is local
    timeout_ms = timeout_ms if timeout_ms is not None else (8000 if place else 2500)
    waited, seen_at = 0, None
    while waited <= timeout_ms:
        cands = await _visible_options(page)
        if place:
            scored = [(s, i, o) for i, (t, o) in enumerate(cands)
                      if (s := place_score(t, want)) is not None]  # fmt: skip
            if scored:
                return max(scored, key=lambda x: (x[0], -x[1]))[2]
        else:
            label = match_option([t for t, _ in cands], want) if cands else None
            if label is not None:
                return next(o for t, o in cands if t == label)
        if cands and seen_at is None:
            seen_at = waited
        if seen_at is not None and waited - seen_at >= grace:
            return None
        await page.wait_for_timeout(250)
        waited += 250
    return None


async def _open_and_choose(
    page: Any, sel: str, want: str, typed: str, *, place: bool = False
) -> bool:
    ctrl = page.locator(sel).first
    await ctrl.click()
    await page.keyboard.press("Control+A")
    await page.keyboard.press("Backspace")
    if typed:
        await page.keyboard.type(typed, delay=15)
    opt = await _wait_option(page, want, place=place)
    if opt is None and typed and not place:
        # the filter text may not survive (punctuation, very long labels): browse instead
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")
        await page.keyboard.press("ArrowDown")
        opt = await _wait_option(page, want, timeout_ms=2500)
    if opt is None:
        await page.keyboard.press("Escape")
        return False
    await opt.click()
    await page.wait_for_timeout(SETTLE_MS)
    return True


async def pick(page: Any, name: str, want: str, *, calling_code: str = "") -> bool:
    """Commit one option of a react-select (or a native <select>); True only if
    the control then HOLDS it. No option matches: nothing is committed."""
    sel = await find_control(page, name)
    if sel is None:
        return False
    if await page.locator(sel).first.evaluate("e => e.tagName") == "SELECT":
        options = await page.locator(sel).first.evaluate("e => [...e.options].map(o => o.text)")
        label = match_option(options, want)
        if label is None:
            return False
        await page.locator(sel).first.select_option(label=label)
    elif not value_matches(
        await select_text(page, name) or "", want, calling_code=calling_code
    ) and not await _open_and_choose(page, sel, want, typed=want[:60]):
        return False
    return value_matches(await select_text(page, name) or "", want, calling_code=calling_code)


async def pick_many(page: Any, name: str, wants: list[str]) -> bool:
    """Every wanted choice of a multi-value field: checkboxes, or a multi react-select."""
    states = await checkbox_states(page, name)
    if states is not None:
        labels = [label for label, _ in states]
        group = await _checkbox_group(page, name)
        for want in wants:
            hit = match_option(labels, want)
            if hit is None:
                return False
            box = group.nth(labels.index(hit))
            if not await box.is_checked():
                try:
                    await box.check(timeout=3000)
                except Exception:
                    await box.click(force=True, timeout=2500)
    else:
        sel = await find_control(page, name)
        if sel is None:
            return False
        for want in wants:
            held = [v.strip() for v in (await select_text(page, name) or "").split(";")]
            if not any(value_matches(h, want) for h in held) and not await _open_and_choose(
                page, sel, want, typed=want[:60]
            ):
                return False
    return _all_held(await select_text(page, name) or "", wants)


def _all_held(got: str, wants: list[str]) -> bool:
    held = [h.strip() for h in got.split(";") if h.strip()]
    return all(any(value_matches(h, w) for h in held) for w in wants)


async def fill_text(page: Any, name: str, value: str) -> bool:
    sel = await find_control(page, name)
    if sel is None:
        return False
    try:
        await page.locator(sel).first.fill(value)
    except Exception:
        await page.locator(sel).first.click()
        await page.keyboard.type(value, delay=10)
    return True


async def upload(page: Any, name: str, path: str) -> bool:
    for sel in (f'input[type="file"][id="{name}"]', f'input[type="file"][name="{name}"]'):
        if await page.locator(sel).count():
            await page.locator(sel).first.set_input_files(path)
            await page.wait_for_timeout(UPLOAD_SETTLE_MS)
            return True
    return False


async def file_name(page: Any, name: str) -> str | None:
    """The attached file's name. Greenhouse REPLACES the file input once a file
    is chosen: the name then shows in the field's group (seen on live forms)."""
    group = f'[aria-labelledby="upload-label-{name}"] .file-upload__filename'
    for sel in (f"{group} p", group):  # the name's own element, else the whole display
        shown = page.locator(sel)
        if await shown.count():
            return (await shown.first.inner_text()).strip()
    for sel in (f'input[type="file"][id="{name}"]', f'input[type="file"][name="{name}"]'):
        if await page.locator(sel).count():
            return await page.locator(sel).first.evaluate(
                "e => e.files && e.files.length ? e.files[0].name : ''"
            )
    return None


# The API's "race" question renders as a Hispanic/Latino select first; the race
# select appears only after that one is answered (seen on live forms).
RACE_GATE = "hispanic_ethnicity"
DECLINE_HINTS = ("decline", "not wish", "prefer not", "don't wish")


async def _race_behind_gate(page: Any) -> bool:
    """The race select is not shown yet, and the Hispanic/Latino one is."""
    if await find_control(page, "race") is not None:
        return False
    return await find_control(page, RACE_GATE) is not None


async def _race_via_gate(page: Any, want: str) -> str | None:
    """For a DECLINED race question whose select is not shown yet: the gate
    select's id, after declining there too. None when that does not apply."""
    if await find_control(page, "race") is not None or await find_control(page, RACE_GATE) is None:
        return None
    if not any(h in want.lower() for h in DECLINE_HINTS):
        return None
    return RACE_GATE


async def pick_location(page: Any, value: str) -> bool:
    """Commit the geocoded city by clicking one of the form's own suggestions.

    Typing alone never sets React's state (the field validates as empty at
    submit), and writing the value through a setter proves nothing about that
    state either: the old pipeline's setter fallback is gone. No suggestion,
    no location."""
    sel = '[id="candidate-location"]'
    if not await page.locator(sel).count():
        return False
    city = value.split(",")[0].strip()
    if not city:
        return False
    if not await _open_and_choose(page, sel, value, typed=city, place=True):
        return False
    return place_score(await location_text(page), value) is not None


async def location_text(page: Any) -> str:
    return await select_text(page, "candidate-location") or ""


# --------------------------------------------------------------------------
# The page as a whole
# --------------------------------------------------------------------------
_UNFILLED_JS = """(planned) => {
  const out = [];
  const seen = new Set(planned);
  for (const e of document.querySelectorAll('input, textarea, select')) {
    const req = e.required || e.getAttribute('aria-required') === 'true';
    const type = (e.getAttribute('type') || '').toLowerCase();
    if (!req || !e.id || type === 'hidden' || type === 'file' || type === 'search') continue;
    if ((e.className || '').toString().includes('requiredInput')) continue;  // react-select shim
    const r = e.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    const id = e.id.replace(/\\[\\]$/, '');
    let empty;
    if (e.getAttribute('role') === 'combobox') {
      const root = e.closest('[class*="select__container"]') || e.parentElement.parentElement;
      empty = !root.querySelector('[class*="single-value"], [class*="multi-value"]');
    } else if (type === 'checkbox' || type === 'radio') {
      empty = !e.checked;
    } else {
      empty = !(e.value || '').trim();
    }
    if (!empty) continue;
    const l = document.querySelector(`label[for="${CSS.escape(e.id)}"]`);
    const label = (l ? l.innerText : e.getAttribute('aria-label') || id).trim().slice(0, 120);
    out.push({id, label, planned: seen.has(id) || seen.has(e.id)});
  }
  return out;
}"""


async def unfilled_required(page: Any, planned: list[str]) -> list[dict[str, Any]]:
    """Required controls still empty after filling: [{id, label, planned}]."""
    return await page.evaluate(_UNFILLED_JS, planned)


async def page_errors(page: Any) -> list[str]:
    try:
        return await page.evaluate(
            """() => [...document.querySelectorAll(
                   '[role=alert], .error, [class*="error-message"]')]
                 .map(e => (e.innerText || '').trim()).filter(t => t && t.length < 160)"""
        )
    except Exception:
        return []


# --------------------------------------------------------------------------
# One form
# --------------------------------------------------------------------------
async def _fill_one(
    page: Any, item: FieldPlan, country: str, calling_code: str, hispanic: str = ""
) -> tuple[bool, str]:
    """(filled?, note). Read-back happens afterwards, for every field."""
    kind, name, value = item["kind"], item["id"], item["value"]
    if kind == "file":
        return await upload(page, name, str(value)), ""
    if kind == "location":
        return await pick_location(page, str(value)), ""
    if kind == "phone":
        if await find_control(page, "country"):
            if not country:
                return (
                    False,
                    "the form asks the phone's country: add identity.country to data/facts.toml",
                )
            if not await pick(page, "country", country, calling_code=calling_code):
                return False, f"could not choose country '{country}'"
        return await fill_text(page, name, str(value)), ""
    if kind == "select":
        if name == "race" and (gate := await _race_via_gate(page, str(value))):
            return await pick(page, gate, str(value)), "declined at the Hispanic/Latino question"
        if name == "race" and hispanic and await _race_behind_gate(page):
            # LEARN: answering, not declining (seen live, Oportun and phData):
            # the race select appears only once the Hispanic/Latino question is
            # answered, so answer that one first, from your facts.
            if not await pick(page, RACE_GATE, hispanic):
                return False, f"could not answer the Hispanic/Latino question ({hispanic!r})"
            await page.wait_for_timeout(SETTLE_MS)
            if await find_control(page, "race") is None:
                return False, "no race question appeared after the Hispanic/Latino one"
        return await pick(page, name, str(value)), ""
    if kind == "multiselect":
        wants = value if isinstance(value, list) else [str(value)]
        return await pick_many(page, name, [str(w) for w in wants]), ""
    return await fill_text(page, name, str(value)), ""


async def _read_back(
    page: Any, item: FieldPlan, country: str, calling_code: str
) -> tuple[str, bool]:
    kind, name, value = item["kind"], item["id"], item["value"]
    if kind == "file":
        got = await file_name(page, name) or ""
        return got, got == Path(str(value)).name
    if kind == "location":
        got = await location_text(page)
        return got, place_score(got, str(value)) is not None
    if kind in ("select", "multiselect"):
        if name == "race" and await find_control(page, "race") is None:
            name = RACE_GATE  # declined at the gate question (see _race_via_gate)
        got = await select_text(page, name) or ""
        wants = value if isinstance(value, list) else [str(value)]
        return got, _all_held(got, [str(w) for w in wants])
    sel = await find_control(page, name)
    got = await page.locator(sel).first.input_value() if sel else ""
    if kind == "phone":
        ok = phone_matches(got, str(value))
        if ok and await find_control(page, "country"):
            held = await select_text(page, "country") or ""
            ok = value_matches(held, country, calling_code=calling_code)
            got = f"{held} {got}".strip()
        return got, ok
    return got, text_matches(got, str(value))


async def fill_form(
    page: Any,
    url: str,
    plan: list[FieldPlan],
    *,
    country: str = "",
    calling_code: str = "",
    hispanic: str = "",
    screenshot: Path | None = None,
    form_timeout_ms: int = 20_000,
    **_: Any,  # the generic portal's options (allowed hosts, reveal): not used here
) -> dict[str, Any]:
    """Open the form, fill it from `plan`, read everything back. Never submits."""
    await page.goto(url, wait_until="load")
    if not on_greenhouse(page.url):
        return {"status": "refused", "url": url, "final_url": page.url,
                "reason": "the form redirected off greenhouse.io; nothing was filled"}  # fmt: skip
    try:
        await page.locator('[id="first_name"]').first.wait_for(
            state="attached", timeout=form_timeout_ms
        )
    except Exception:
        return {"status": "problems", "url": url, "final_url": page.url, "fields": [],
                "problems": ["no application form on the page (posting closed?)"],
                "warnings": [], "unfilled": [], "page_errors": await page_errors(page)}  # fmt: skip

    # LEARN: text boxes work as soon as the HTML is there; react-select
    # dropdowns only once React has started. Seen live (a capco form): on one
    # load every dropdown failed while every text box filled, and the same
    # dropdowns picked fine on the next load. Wait for the network to go quiet,
    # then give each field that failed one more try.
    with contextlib.suppress(Exception):  # a page that keeps polling never goes quiet
        await page.wait_for_load_state("networkidle", timeout=NETWORK_IDLE_MS)
    problems: list[str] = []
    warnings: list[str] = []
    notes: dict[str, str] = {}

    async def fill(item: FieldPlan) -> None:
        try:
            ok, note = await _fill_one(page, item, country, calling_code, hispanic)
        except Exception as exc:
            ok, note = False, f"error while filling: {str(exc).splitlines()[0][:120]}"
        if ok:
            notes.pop(item["id"], None)
        else:
            notes[item["id"]] = note or "could not be filled"
        await page.wait_for_timeout(50)

    for item in plan:
        await fill(item)
    if failed := [item for item in plan if item["id"] in notes]:
        await page.wait_for_timeout(RETRY_AFTER_MS)
        for item in failed:
            await fill(item)

    await page.wait_for_timeout(READBACK_SETTLE_MS)
    fields: list[FieldResult] = []
    for item in plan:  # LEARN: read EVERYTHING back; an error reading counts as wrong
        try:
            got, ok = await _read_back(page, item, country, calling_code)
        except Exception as exc:
            got, ok = "", False
            notes.setdefault(
                item["id"], f"could not be read back: {str(exc).splitlines()[0][:120]}"
            )
        wanted = item["value"] if not isinstance(item["value"], list) else "; ".join(item["value"])
        if item["kind"] == "file":
            wanted = Path(str(item["value"])).name
        note = notes.get(item["id"], "" if ok else "the form holds something else")
        fields.append(FieldResult(id=item["id"], label=item["label"], wanted=str(wanted),
                                  got=got, ok=ok, note="" if ok else note))  # fmt: skip
        if not ok:
            line = f"{item['label']}: {note}" + (f" (holds {got[:40]!r})" if got else "")
            (warnings if item["voluntary"] else problems).append(line)

    planned = [i["id"] for i in plan] + (["country"] if any(i["kind"] == "phone" for i in plan)
                                         else [])  # fmt: skip
    unfilled = [u for u in await unfilled_required(page, planned) if not u["planned"]]
    problems += [f"{u['label']}: required, but not in the approved answers" for u in unfilled]
    shot = ""
    if screenshot is not None:
        await asyncio.to_thread(screenshot.parent.mkdir, parents=True, exist_ok=True)
        await page.screenshot(path=str(screenshot), full_page=True)
        shot = str(screenshot)
    return {
        "status": "problems" if problems else "filled",
        "url": url,
        "final_url": page.url,
        "fields": fields,
        "problems": problems,
        "warnings": warnings,
        "unfilled": unfilled,
        "page_errors": await page_errors(page),
        "screenshot": shot,
    }


# --------------------------------------------------------------------------
# Submitting (M6b): only ever called by apply/submit.py, after every gate
# --------------------------------------------------------------------------
CONFIRM_TEXTS = (
    "thank you for applying",
    "thanks for applying",
    "application submitted",
    "application has been submitted",
    "we received your application",
    "we have received your application",
    "application received",
)
OTP_INPUTS = 'input[id^="security-input-"]'


async def submit_button(page: Any) -> Any:
    """The form's submit button, visible and enabled; raises if it is not ready.
    Failing here is BEFORE any click, so nothing can have been sent."""
    btn = page.locator('button[type="submit"], button:has-text("Submit application")').first
    await btn.wait_for(state="visible", timeout=15_000)
    if not await btn.is_enabled():
        raise RuntimeError("the submit button is disabled")
    return btn


async def confirmation(page: Any) -> tuple[bool, str]:
    """(confirmed?, the page's last text). Text phrases or a confirmation URL."""
    try:
        body = await page.inner_text("body")
    except Exception:
        body = ""
    low, url = body.lower(), page.url or ""
    ok = (
        any(t in low for t in CONFIRM_TEXTS) or "/confirmation" in url or ("application_id=" in url)
    )
    return ok, body.strip()[-1200:]


async def wait_outcome(page: Any, timeout_s: float) -> tuple[str, str]:
    """After a click: ("confirmed" | "otp" | "none", page text), polling."""
    waited = 0.0
    text = ""
    while waited <= timeout_s:
        ok, text = await confirmation(page)
        if ok:
            return "confirmed", text
        if await page.locator(OTP_INPUTS).count():
            return "otp", text
        await page.wait_for_timeout(500)
        waited += 0.5
    return "none", text


async def enter_code(page: Any, code: str) -> None:
    """Type an emailed security code (one character per box) and submit it."""
    boxes = page.locator(OTP_INPUTS)
    for i, ch in enumerate(code):
        if i < await boxes.count():
            await boxes.nth(i).fill(ch)
        else:
            await page.keyboard.type(ch)
    await page.wait_for_timeout(300)
    await page.locator('button[type="submit"], button:has-text("Submit")').first.click()
