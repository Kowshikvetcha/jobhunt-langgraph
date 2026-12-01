"""Any other ATS's application form, read from the page itself (M6c, ADR-032).

Ported from the old pipeline's generic filler (jh/portal.py: ENUMERATE_JS,
find_form_target, _write, _read, submit) to async Playwright. Greenhouse keeps
its own module: its questions come from an API and its widgets are known.

    read_form   open the form (or reveal it behind an "Apply" button), find the
                document holding it (the page or an iframe), list every
                control across the light DOM and open shadow roots
    fill_form   open it again, fill each field from the plan BY KEY, read
                every field back, list required fields the plan did not cover
    submit_button / wait_outcome   used only by apply/submit.py (M6b)

A field's KEY is how it is found again in a later page load, possibly days
later: its `name` attribute, else a stable `id`, else its label, with "#2",
"#3" for repeats. The `data-jh-id` tags the enumerator writes are only valid
until the next enumeration.

Rules (ADR-029, unchanged): fill only from the plan; read everything back; an
error while reading counts as wrong; never press Enter in a field (it can
submit a form); never click anything that could submit while filling. The
page is only ever the posting's own site (`allowed_hosts`).
"""

from __future__ import annotations

import asyncio
import datetime as dt
import re
from pathlib import Path
from typing import Any, Literal, NotRequired
from urllib.parse import urlparse

from typing_extensions import TypedDict

from jobhunt.answers.dates import format_date, to_date
from jobhunt.answers.resolvers import EEO_RE, match_option, norm_label
from jobhunt.apply.channels.greenhouse import (
    CONFIRM_TEXTS,
    FieldPlan,
    FieldResult,
    phone_matches,
    place_score,
    text_matches,
)

# Where each ATS shows its application form, from the board's token and job id.
FORM_URLS = {
    "lever": "https://jobs.lever.co/{token}/{id}/apply",
    "ashby": "https://jobs.ashbyhq.com/{token}/{id}/application",
    "workable": "https://apply.workable.com/{token}/j/{id}/apply/",
    "recruitee": "https://{token}.recruitee.com/o/{id}/c/new",
    "breezy": "https://{token}.breezy.hr/p/{id}/apply",
    # the posting page: its "I'm interested" button reveals the form
    "smartrecruiters": "https://jobs.smartrecruiters.com/{token}/{id}",
}
# The ATS's own domains: a form may load from them (or redirect between them).
ATS_DOMAINS = {
    "lever": ("lever.co",),
    "ashby": ("ashbyhq.com",),
    "workable": ("workable.com",),
    "recruitee": ("recruitee.com",),
    "breezy": ("breezy.hr",),
    "smartrecruiters": ("smartrecruiters.com",),
}
# Sites whose application flow needs an account and several steps: you apply.
HANDOFF_HOSTS = ("myworkdayjobs.com", "workday.com", "avature.net", "icims.com", "taleo.net",
                 "successfactors.", "oraclecloud.com", "brassring.com")  # fmt: skip
PORTAL_ATS = tuple(FORM_URLS)

Widget = Literal["text", "textarea", "select", "radio", "checkbox", "checkboxes", "buttons", "date",
                 "combobox", "file"]  # fmt: skip


class PortalField(TypedDict):
    key: str  # how the field is found again: "name:email", "id:phone", "label:notice period"
    label: str  # "" when the enumerator found no label (the form agent may read one)
    kind: Widget
    required: bool
    options: list[str]  # select / radio / buttons / checkbox-group labels
    values: list[str]  # <option value=...> of a native select (parallel to options)
    selector: str  # '[data-jh-id="7"]' (valid until the next enumeration)
    items: list[str]  # one selector per option (radio / checkbox groups)
    fmt: NotRequired[str]  # a date field's format, from its placeholder ("MM/DD/YYYY")


# --------------------------------------------------------------------------
# Hosts
# --------------------------------------------------------------------------
_SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu", "ltd", "plc"}


def site_of(url: str) -> str:
    """The registrable part of a URL's host: 'careers.acme.co.uk' -> 'acme.co.uk'."""
    host = (urlparse(url or "").hostname or "").lower().rstrip(".")
    parts = host.split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in _SECOND_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def allowed_hosts(url: str, ats: str = "") -> tuple[str, ...]:
    """The posting's own site plus the ATS's domains: the only places a form may be."""
    return tuple(dict.fromkeys([site_of(url), *ATS_DOMAINS.get(ats, ())]))


def host_allowed(url: str, allowed: tuple[str, ...]) -> bool:
    host = (urlparse(url or "").hostname or "").lower().rstrip(".")
    return bool(host) and any(host == d or host.endswith("." + d) for d in allowed if d)


def needs_handoff(url: str) -> bool:
    host = (urlparse(url or "").hostname or "").lower()
    return any(h in host for h in HANDOFF_HOSTS)


def form_url(job: dict[str, Any]) -> str:
    """The form for a job: from its ATS ids when known, else its own URL."""
    ats, token, jid = job.get("ats") or "", job.get("board_token"), job.get("ats_job_id")
    if ats in FORM_URLS and token and jid:
        return FORM_URLS[ats].format(token=token, id=jid)
    return job.get("url") or ""


# --------------------------------------------------------------------------
# Reading the page (runs IN the page)
# --------------------------------------------------------------------------
# Walks the document and every OPEN shadow root (Playwright's CSS engine
# pierces open shadow roots, so '[data-jh-id="n"]' works from Python), tags
# each control and returns plain dicts. Old tags are removed first: a stale
# tag on an element that is now hidden must not collide with a new number.
ENUMERATE_JS = r"""
() => {
  const out = []; let n = 0;
  const SKIP = new Set(['hidden','submit','button','image','reset','search']);
  const CTRL = 'input:not([type=hidden]), textarea, select, button[aria-pressed], [role=combobox]';
  const vis = el => { const r = el.getClientRects(); if (!r.length) return false;
    const s = getComputedStyle(el); return s.visibility !== 'hidden' && s.display !== 'none'; };
  const txt = s => (s || '').replace(/\s+/g, ' ').trim();
  const roots = [];
  const walk = (root) => { roots.push(root);
    root.querySelectorAll('*').forEach(e => { if (e.shadowRoot) walk(e.shadowRoot); }); };
  walk(document);
  for (const root of roots) root.querySelectorAll('[data-jh-id]').forEach(e => e.removeAttribute('data-jh-id'));
  const byId = (root, i) => (root.getElementById ? root.getElementById(i) : root.querySelector('#' + CSS.escape(i))) || document.getElementById(i);
  // RENDERED text only: innerText, never textContent (an icon's hidden
  // "SVGs not supported" fallback text is not a label), and nothing of an <svg>
  const vt = nd => nd.nodeType === 3 ? nd.textContent : (nd.nodeType === 1 && !(nd instanceof SVGElement) ? (nd.innerText || '') : '');
  const holds = (nd, ctrls) => nd.nodeType === 1 && ctrls.some(c => nd === c || nd.contains(c));
  // a box's text without its child that holds the control(s): the "ATTACH
  // RESUME/CV" button text inside Lever's <label> is not the question
  const besides = (box, ctrls) => {
    // unwrap pure wrappers first: ONE element child holding the control, no text of its own
    while (box.children.length === 1 && holds(box.children[0], ctrls) && !ctrls.includes(box.children[0])
           && ![...box.childNodes].some(c => c.nodeType === 3 && txt(c.textContent))) box = box.children[0];
    return txt([...box.childNodes].filter(ch => !holds(ch, ctrls)).map(vt).join(' '));
  };
  // The largest ancestor holding ONLY this field's controls is the field's own
  // block: its other text is the question (Lever's custom question cards).
  const block = (ctrls) => {
    let cur = ctrls[0].parentElement, best = null;
    for (let up = 0; up < 6 && cur && cur.tagName !== 'FORM' && cur !== document.body; up++, cur = cur.parentElement) {
      const others = [...cur.querySelectorAll(CTRL)].filter(c => !ctrls.includes(c) && vis(c) && c.getAttribute('aria-hidden') !== 'true');
      if (others.length) break;
      best = cur;
    }
    const t = best ? besides(best, ctrls) : '';
    return t.length <= 400 ? t : '';  // more than a question: not a label
  };
  // The accessible-name order: aria-labelledby, aria-label, <label>, then the
  // field's block, and only then placeholder/title ("Type your response" is no question)
  const labelOf = (el, root) => {
    let t = '';
    for (const i of (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean)) {
      const x = byId(root, i); if (x && txt(vt(x))) { t = txt(vt(x)); break; } }
    if (!t) t = txt(el.getAttribute('aria-label'));
    if (!t && el.id) { const l = root.querySelector('label[for="' + CSS.escape(el.id) + '"]'); if (l) t = besides(l, [el]) || txt(l.innerText); }
    if (!t) { const l = el.closest('label'); if (l) t = besides(l, [el]) || txt(l.innerText); }
    if (!t) t = block([el]);
    if (!t) t = txt(el.getAttribute('placeholder')) || txt(el.getAttribute('title'));
    return t.slice(0, 300);
  };
  const marked = label => /^\s*[*✱]|[*✱]\s*$/.test(label) || /\(required\)/i.test(label);
  // a label whose CLASS says required, the asterisk drawn by CSS (Ashby:
  // "_required_f7cvd_91"), so it is not in the label's text
  const reqClass = x => !!x && /(^|[\s_-])required($|[\s_-])/i.test(String(x.className || ''));
  const req = (el, label) => el.required || el.getAttribute('aria-required') === 'true' || marked(label)
    || [...(el.labels || [])].some(reqClass);
  const tag = el => { const id = String(++n); el.setAttribute('data-jh-id', id); return '[data-jh-id="' + id + '"]'; };
  const UNSTABLE_ID = /^(:r|«r|react-select-\d|mui-\d|headlessui-|downshift-\d)/i;
  // a generated tail, new on every page load: Workable's file input is
  // "input_files_input_KuXgZYPFNBcKYNJt" (mixed case), others use UUIDs
  const RANDOM_TAIL = /[_-](?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*[A-Z])(?=[A-Za-z0-9]*[A-Z][A-Za-z0-9]*[A-Z])[A-Za-z0-9]{10,}$|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/;
  const keyOf = (el, label) => {
    const nm = el.getAttribute('name') || '';
    if (nm) return 'name:' + nm;
    if (el.id && !UNSTABLE_ID.test(el.id) && !RANDOM_TAIL.test(el.id)) return 'id:' + el.id;
    return 'label:' + label.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim().slice(0, 60);
  };
  const groupLabel = (el, root) => {
    const grp = el.closest('fieldset, [role=radiogroup], [role=group]');
    let q = '';
    if (grp) { const lg = grp.querySelector('legend'); q = txt(lg ? lg.innerText : '') || txt(grp.getAttribute('aria-label'));
      if (!q && grp.getAttribute('aria-labelledby')) { const x = byId(root, grp.getAttribute('aria-labelledby')); q = x ? txt(vt(x)) : ''; } }
    return q.slice(0, 300);
  };
  const groups = {}; const members = new Map();  // group -> its elements (not returned)
  for (const root of roots) {
    const boxes = {};  // checkboxes sharing a name: a multi-choice group
    root.querySelectorAll('input[type=checkbox][name]').forEach(e => { if (vis(e)) boxes[e.name] = (boxes[e.name] || 0) + 1; });
    root.querySelectorAll('input, textarea, select, [role=combobox]').forEach(el => {
      const tg = el.tagName.toLowerCase(); const ty = (el.getAttribute('type') || '').toLowerCase();
      if (tg === 'input' && SKIP.has(ty)) return;
      if (ty !== 'file' && !vis(el)) return;
      if (el.getAttribute('aria-hidden') === 'true' && ty !== 'file') return;
      if (tg !== 'input' && tg !== 'textarea' && tg !== 'select' && el.querySelector('input')) return;  // a wrapper with role=combobox
      const groupKind = ty === 'radio' ? 'radio' : (ty === 'checkbox' && el.name && boxes[el.name] > 1 ? 'checkboxes' : '');
      if (groupKind) {
        const g = groupKind + '|' + el.name;
        const own = el.closest('label');
        const lab = (own ? besides(own, [el]) : '') || (el.id ? txt((root.querySelector('label[for="' + CSS.escape(el.id) + '"]') || {}).innerText) : '') || txt(el.getAttribute('aria-label')) || el.value;
        if (!groups[g]) {
          groups[g] = {key: 'name:' + el.name, label: groupLabel(el, root), kind: groupKind, required: false, options: [], values: [], selector: '', items: []};
          members.set(groups[g], []); out.push(groups[g]); }
        groups[g].required = groups[g].required || el.required || el.getAttribute('aria-required') === 'true';
        groups[g].options.push(lab); groups[g].items.push(tag(el)); members.get(groups[g]).push(el); return;
      }
      const label = labelOf(el, root);
      let kind = 'text', options = [], values = [], fmt = '';
      // a date: <input type=date>, or a text box whose placeholder is a date
      // format ("MM/DD/YYYY") or that sits in a date picker
      const ph = (el.getAttribute('placeholder') || '').trim();
      const DATE_PH = /^(?:dd|mm|yyyy|yy)([\/.\-])(?:dd|mm|yyyy|yy)\1(?:dd|mm|yyyy|yy)$/i;
      if (ty === 'file') kind = 'file';
      else if (ty === 'date') { kind = 'date'; fmt = 'YYYY-MM-DD'; }
      else if (tg === 'input' && (ty === '' || ty === 'text' || ty === 'tel')
               && (DATE_PH.test(ph) || el.closest('[class*="datepicker" i]'))) {
        kind = 'date'; fmt = DATE_PH.test(ph) ? ph.toUpperCase() : ''; }
      else if (tg === 'textarea') kind = 'textarea';
      else if (tg === 'select') { kind = 'select'; const ops = Array.from(el.options).filter(o => txt(o.textContent) && !o.disabled);
        options = ops.map(o => txt(o.textContent)); values = ops.map(o => String(o.value || '')); }
      else if (el.getAttribute('role') === 'combobox' || el.getAttribute('aria-autocomplete') === 'list') kind = 'combobox';
      else if (ty === 'checkbox') { kind = 'checkbox'; options = ['Yes', 'No']; }
      // a checkbox is required only by its own markup: "a phone number is
      // required" next to an optional SMS-consent box is help text
      const rq = ty === 'checkbox' ? (el.required || el.getAttribute('aria-required') === 'true' || /[*✱]\s*$/.test(label)) : req(el, label);
      out.push({key: keyOf(el, label), label, kind, required: rq, options, values, fmt, selector: tag(el), items: []});
    });
    // Yes/No questions rendered as <button> pairs with aria-pressed (Ashby)
    const seen = new Set();
    root.querySelectorAll('button[aria-pressed]').forEach(b => {
      const p = b.parentElement; if (!p || seen.has(p) || !vis(b)) return; seen.add(p);
      const bs = Array.from(p.querySelectorAll(':scope > button[aria-pressed]'));
      if (bs.length < 2) return;
      // the fieldset's legend, else the heading right before the buttons, else the block
      const prev = p.previousElementSibling;
      const label = groupLabel(p, root) || (prev && !prev.querySelector(CTRL) ? txt(vt(prev)).slice(0, 300) : '') || block(bs);
      out.push({key: 'buttons:' + label.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim().slice(0, 60), label, kind: 'buttons',
                required: marked(label) || reqClass(prev) || reqClass(p) || !!p.closest('[aria-required=true]'),
                options: bs.map(x => txt(x.textContent)), values: [], selector: tag(p), items: []});
    });
  }
  // radio / checkbox groups without a legend: their block's text
  for (const [g, els] of members) {
    if (!g.label) g.label = block(els);
    g.required = g.required || marked(g.label);
  }
  return out;
}
"""  # noqa: E501

READ_JS = r"""
(el) => {
  const ty = (el.getAttribute('type') || '').toLowerCase();
  if (ty === 'file') return Array.from(el.files || []).map(f => f.name).join(',');
  if (el.querySelector && el.querySelector(':scope > button[aria-pressed]')) {
    const b = el.querySelector(':scope > button[aria-pressed="true"]');
    return b ? (b.textContent || '').trim() : '';
  }
  if (el.tagName === 'SELECT') { const o = el.options[el.selectedIndex]; return o && o.value !== '' ? (o.textContent || '').trim() : ''; }
  if (ty === 'checkbox' || ty === 'radio') return el.checked ? 'Yes' : 'No';
  if (el.getAttribute('role') === 'combobox' || el.getAttribute('aria-autocomplete') === 'list') {
    const box = el.closest('[class*="container"], [class*="select"]') || el.parentElement;
    const v = box ? box.querySelector('[class*="single-value"], [class*="singleValue"]') : null;
    if (v && (v.innerText || '').trim()) return v.innerText.trim();
  }
  return el.value !== undefined ? el.value : (el.textContent || '').trim();
}
"""  # noqa: E501

# The name of an attached file, when the page replaces the file input after an
# upload (Greenhouse does): look for the file's name in the field's surroundings.
FILE_SHOWN_JS = r"""
(el, name) => {
  let cur = el;
  for (let up = 0; up < 5 && cur; up++, cur = cur.parentElement || (cur.getRootNode && cur.getRootNode().host)) {
    if ((cur.innerText || '').includes(name)) return name;
  }
  return '';
}
"""  # noqa: E501


def clean_label(text: str) -> str:
    """One line, without the required marker: 'Full name *' -> 'Full name'."""
    t = re.sub(r"\s+", " ", (text or "").replace("✱", " ")).strip()
    return re.sub(r"^\*+\s*|\s*\*+$", "", t)


async def enumerate_fields(target: Any) -> list[PortalField]:
    """Every control of the document `target` (a Page or a Frame), with unique keys."""
    raw = await target.evaluate(ENUMERATE_JS)
    fields: list[PortalField] = []
    counts: dict[str, int] = {}
    for f in raw:
        label = clean_label(f.get("label") or "")
        opts, vals = list(f.get("options") or []), list(f.get("values") or [])
        if f["kind"] == "select" and len(vals) == len(opts):
            # a placeholder like "Select..." with an empty value is not a choice
            pairs = [(o, v) for o, v in zip(opts, vals, strict=True) if o and v != ""]
            opts, vals = [o for o, _ in pairs], [v for _, v in pairs]
        key = f["key"] if f["key"] not in ("label:", "buttons:") else f"{f['kind']}:"
        counts[key] = counts.get(key, 0) + 1
        if counts[key] > 1:
            key = f"{key}#{counts[key]}"
        fields.append(PortalField(
            key=key, label=label, kind=f["kind"], required=bool(f["required"]), options=opts,
            values=vals, selector=f["selector"], items=list(f.get("items") or []),
            fmt=str(f.get("fmt") or ""),
        ))  # fmt: skip
    return fields


ATS_SITES = {d for ds in ATS_DOMAINS.values() for d in ds} | {"greenhouse.io"}


async def find_form_target(page: Any) -> tuple[Any, list[PortalField]]:
    """(the document holding the form, its fields): the page, or the child frame
    with the most fields (Lever, Ashby, Workable and SmartRecruiters may embed
    the form in an iframe). Only frames of the page's own site or an ATS count:
    a third party's iframe is never filled. A frame that cannot be read
    (navigating) is skipped."""
    best, best_fields = page, await enumerate_fields(page)
    home = site_of(page.url)
    for frame in page.frames:
        if frame is page.main_frame or site_of(frame.url) not in ({home} | ATS_SITES):
            continue
        try:
            fields = await enumerate_fields(frame)
        except Exception:
            continue
        if len(fields) > len(best_fields):
            best, best_fields = frame, fields
    return best, best_fields


# --------------------------------------------------------------------------
# Opening the form
# --------------------------------------------------------------------------
REVEAL_RE = re.compile(
    r"^\s*(apply|apply now|apply for this (job|position|role)|apply to this (job|position|role)|"
    r"apply online|i'?m interested|start (your )?application)\s*[.!>»→]*\s*$", re.I)  # fmt: skip
CLICKABLE = "a[href], button, [role=button], input[type=button]"


async def reveal_candidates(target: Any) -> list[tuple[str, Any]]:
    """Visible "Apply"-like buttons or links, one per distinct text: [(text, locator)]."""
    out: dict[str, Any] = {}
    loc = target.locator(CLICKABLE)
    for i in range(min(await loc.count(), 80)):
        b = loc.nth(i)
        try:
            if not await b.is_visible():
                continue
            text = re.sub(r"\s+", " ", await b.inner_text(timeout=500) or "").strip()
        except Exception:
            continue
        if text and REVEAL_RE.match(text) and text.lower() not in out:
            out[text.lower()] = (text, b)
    return list(out.values())


async def click_reveal(page: Any, button: Any, allowed: tuple[str, ...]) -> str:
    """Click an "Apply" button/link that shows the form. '' when done, else why not.

    Only on a page with NO form fields (nothing typed, nothing to submit), and
    only if it stays on the posting's site: a link elsewhere is never followed."""
    href = await button.get_attribute("href")
    if href and not href.startswith(("#", "javascript:")):
        absolute = await button.evaluate("e => e.href")
        if not host_allowed(absolute, allowed):
            return f"the Apply link leads off the posting's site ({site_of(absolute)})"
        await page.goto(absolute, wait_until="domcontentloaded")  # same tab, even for target=_blank
    else:
        await button.click(timeout=4000)
    await page.wait_for_timeout(REVEAL_SETTLE_MS)
    if not host_allowed(page.url, allowed):
        return f"the Apply button left the posting's site ({site_of(page.url)})"
    return ""


REVEAL_SETTLE_MS = 1500
POLL_MS = 500
BUTTON_GRACE_MS = 2500


async def wait_fields(page: Any, timeout_ms: int) -> tuple[Any, list[PortalField]]:
    """Poll until the form shows fields (React forms render after load) or time
    runs out. A page that shows an "Apply" button and still no field after
    BUTTON_GRACE_MS is a posting page: waiting longer would not change it."""
    waited = 0
    target, fields = await find_form_target(page)
    while not fields and waited < timeout_ms:
        await page.wait_for_timeout(POLL_MS)
        waited += POLL_MS
        target, fields = await find_form_target(page)
        if not fields and waited >= BUTTON_GRACE_MS and await reveal_candidates(page):
            break
    return target, fields


CAPTCHA_HOSTS = ("captcha-delivery.com", "hcaptcha.com", "recaptcha", "challenges.cloudflare.com",
                 "arkoselabs.com", "funcaptcha.com")  # fmt: skip


async def bot_check(page: Any) -> bool:
    """A captcha frame on a page with no form: the site stopped us. Never solved,
    never worked around: the job is handed to you."""
    return any(h in (f.url or "") for f in page.frames for h in CAPTCHA_HOSTS)


async def open_combobox(loc: Any, page: Any) -> None:
    """Open a combobox's list: a click, else (an overlay takes the click, as on
    Workable) focus + ArrowDown. Never Enter: it can submit the form."""
    try:
        await loc.click(timeout=2000)
    except Exception:
        await loc.focus()
        await loc.press("ArrowDown")
    await page.wait_for_timeout(SETTLE_MS)


async def combobox_options(target: Any, page: Any, f: PortalField) -> list[str]:
    """The choices of a READ-ONLY combobox (a select drawn as a list): open it,
    read the options, close it. Nothing is chosen. A combobox you type into
    (a city search) has no fixed choices: []."""
    loc = target.locator(f["selector"]).first
    try:
        if not await loc.evaluate("e => e.readOnly === true"):
            return []
        await open_combobox(loc, page)
        opts = target.locator(OPTION_SEL)
        out = []
        for i in range(min(await opts.count(), 80)):
            o = opts.nth(i)
            if await o.is_visible():
                text = re.sub(r"\s+", " ", await o.inner_text() or "").strip()
                if text and text not in out:
                    out.append(text)
        await loc.press("Escape")
        return out
    except Exception:
        return []


async def password_field(target: Any) -> bool:
    loc = target.locator('input[type="password"]')
    for i in range(min(await loc.count(), 5)):
        if await loc.nth(i).is_visible():
            return True
    return False


async def open_form(
    page: Any, url: str, allowed: tuple[str, ...], *, reveal: str | None = None,
    timeout_ms: int = 15_000,
) -> tuple[Any, list[PortalField], str]:  # fmt: skip
    """Load the form: (target, fields, '' or why it cannot be used).

    `reveal`: the text of the "Apply" button a previous reading clicked to show
    the form; it is clicked again, by that exact text, to get the same form."""
    if not host_allowed(url, allowed):
        return page, [], f"the form URL is off the posting's site ({site_of(url)})"
    await page.goto(url, wait_until="domcontentloaded")
    if not host_allowed(page.url, allowed):
        return page, [], f"the form redirected off the posting's site ({site_of(page.url)})"
    target, fields = await wait_fields(page, timeout_ms if reveal is None else REVEAL_SETTLE_MS)
    if not host_allowed(page.url, allowed):  # a script may redirect after the load
        return page, [], f"the form redirected off the posting's site ({site_of(page.url)})"
    if reveal and not fields:
        buttons = await reveal_candidates(page)
        hit = next((b for t, b in buttons if t.lower() == reveal.lower()), None)
        if hit is None:
            return page, [], f"the '{reveal}' button is no longer on the page"
        why = await click_reveal(page, hit, allowed)
        if why:
            return page, [], why
        target, fields = await wait_fields(page, timeout_ms)
        if not host_allowed(page.url, allowed):
            return page, [], f"the form redirected off the posting's site ({site_of(page.url)})"
    return target, fields, ""


# --------------------------------------------------------------------------
# Reading: the questions a form asks
# --------------------------------------------------------------------------
async def read_form(page: Any, url: str, allowed: tuple[str, ...], *,
                    timeout_ms: int = 15_000) -> dict[str, Any]:  # fmt: skip
    """Open the form and list its fields. Never types, never submits.

    status: "read" (fields, every required one labelled), "incomplete" (no
    fields, or a required field without a label: the form agent may help),
    "handoff" (an account is needed), "refused" (off the posting's site)."""
    target, fields, why = await open_form(page, url, allowed, timeout_ms=timeout_ms)
    base = {"url": url, "reveal": None}
    if why:
        return {**base, "status": "refused", "final_url": page.url, "reason": why, "fields": []}
    if not fields:
        # A posting page whose form is behind ONE unambiguous "Apply" button.
        buttons = await reveal_candidates(page)
        if len(buttons) == 1:
            text, button = buttons[0]
            why = await click_reveal(page, button, allowed)
            if why:
                return {**base, "status": "refused", "final_url": page.url, "reason": why,
                        "fields": []}  # fmt: skip
            base["reveal"] = text
            target, fields = await wait_fields(page, timeout_ms)
    if not fields and await bot_check(page):
        return {**base, "status": "handoff", "final_url": page.url, "fields": [],
                "reason": "the site shows a bot check (captcha): apply by hand"}  # fmt: skip
    for f in fields:
        if f["kind"] == "combobox" and not f["options"]:
            f["options"] = await combobox_options(target, page, f)
    if await password_field(target):
        return {**base, "status": "handoff", "final_url": page.url, "fields": fields,
                "reason": "the form asks for a password: it needs an account"}  # fmt: skip
    # An optional field without a label is left blank; a required one needs reading.
    unlabelled = [f["key"] for f in fields if not f["label"] and f["required"]]
    status = "read" if fields and not unlabelled else "incomplete"
    reason = ("no form fields on the page" if not fields
              else f"{len(unlabelled)} required field(s) without a label" if unlabelled
              else "")  # fmt: skip
    return {**base, "status": status, "final_url": page.url, "fields": fields,
            "frame": "" if target is page else target.url, "reason": reason}  # fmt: skip


def public_fields(fields: list[PortalField]) -> list[dict[str, Any]]:
    """Fields as kept in the thread's state: no page-local selectors."""
    keep = ("key", "label", "kind", "required", "options")
    return [{k: f[k] for k in keep} for f in fields]


QUESTION_KINDS = {"text": "text", "textarea": "textarea", "combobox": "text", "file": "file",
                  "date": "date",
                  "select": "select", "radio": "select", "buttons": "select",
                  "checkbox": "select", "checkboxes": "multiselect"}  # fmt: skip


def _question_kind(f: dict[str, Any]) -> str:
    if f["kind"] == "combobox" and f["options"]:
        return "select"  # a read-only combobox is a select
    return QUESTION_KINDS[f["kind"]]


def questions_from(fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The page's fields as Questions for the answers subgraph (id = field key).

    An optional field with no label is left out (left blank); a required one
    would be a question nobody can answer, so the reading hands it to you."""
    out = []
    for f in fields:
        if not f["label"]:
            continue
        out.append({
            "id": f["key"], "label": f["label"], "required": f["required"],
            "kind": _question_kind(f), "options": list(f["options"]),
            "section": "eeo" if EEO_RE.search(norm_label(f["label"])) else "custom",
        })  # fmt: skip
    return out


# --------------------------------------------------------------------------
# Writing one field
# --------------------------------------------------------------------------
SETTLE_MS = 200
OPTION_SEL = "[role=option], spl-select-option"
_YES = {"yes", "true", "y", "__consent__", "i agree", "agree", "consent"}
_NO = {"no", "false", "n", "__decline__"}


def _one(value: Any) -> str:
    return "; ".join(map(str, value)) if isinstance(value, list) else str(value)


def _is_place(item: FieldPlan) -> bool:
    """A city field: suggestions are geocoded places, matched by place_score."""
    return item["kind"] == "location" or item.get("source", "").startswith(
        ("facts:identity.location", "facts:identity.city"))  # fmt: skip


async def _choose_suggestion(target: Any, page: Any, want: str, place: bool) -> str | None:
    """After typing in a combobox: click the suggestion that IS the wanted value
    and return its text. '' when no suggestions appear at all (a free-text
    field); None when suggestions appear and none of them is the value."""
    for _ in range(12):  # suggestions load from a server: up to ~3 s
        opts = target.locator(OPTION_SEL)
        cands = []
        for i in range(min(await opts.count(), 60)):
            o = opts.nth(i)
            try:
                if await o.is_visible():
                    cands.append(((await o.inner_text() or "").strip(), o))
            except Exception:
                continue
        if cands:
            if place:
                scored = [(s, -i, t, o) for i, (t, o) in enumerate(cands)
                          if (s := place_score(t, want)) is not None]  # fmt: skip
                best = max(scored, key=lambda x: (x[0], x[1])) if scored else None
                text, hit = (best[2], best[3]) if best else ("", None)
            else:
                text = match_option([t for t, _ in cands], want) or ""
                hit = next((o for t, o in cands if t == text), None) if text else None
            if hit is None:
                return None
            await hit.click(timeout=4000)
            return text
        await page.wait_for_timeout(250)
    return ""


async def write(target: Any, page: Any, f: PortalField, item: FieldPlan, value: str) -> str:
    """Write one field. Returns the option label it chose (what the read-back must
    show) or ''. Raises on anything it cannot write."""
    kind = f["kind"]
    loc = target.locator(f["selector"]).first if f["selector"] else None
    if kind in ("radio", "checkboxes"):
        wants = item["value"] if isinstance(item["value"], list) else [value]
        picks = []
        for want in wants:
            pick = match_option(f["options"], str(want))
            if pick is None:
                raise ValueError(f"no option matches {want!r}")
            picks.append(pick)
        for opt, sel in zip(f["options"], f["items"], strict=True):
            box = target.locator(sel).first
            if opt in picks:
                await box.check(timeout=4000)
            elif kind == "checkboxes" and await box.is_checked():
                await box.uncheck(timeout=4000)
        return "; ".join(picks)
    assert loc is not None
    if kind == "file":
        await loc.set_input_files(value)
        await page.wait_for_timeout(UPLOAD_SETTLE_MS)
        return ""
    if kind == "date":
        # LEARN: the approved answer may be relative ("in 30 days"); it becomes
        # a date here, on the day the form is filled, in the field's own format.
        when = to_date(value, dt.date.today())
        if when is None:
            raise ValueError(f"not a date: {value!r}")
        text = format_date(when, f.get("fmt", ""))
        if f.get("fmt") == "YYYY-MM-DD" and await loc.evaluate("e => e.type === 'date'"):
            await loc.fill(text, timeout=4000)  # a native date input takes ISO only via fill
        else:
            # LEARN: masked date pickers (Workable's, seen live) drop a value set in
            # one go, as fill() does: keys, one at a time. focus(), not click(): a
            # cookie dialog may cover the page, and keys need no pointer.
            await loc.focus(timeout=4000)
            await loc.press("ControlOrMeta+A")
            await loc.press("Backspace")
            await loc.press_sequentially(text, delay=30)
        await loc.press("Tab")  # closes a date picker; never Enter
        await page.wait_for_timeout(SETTLE_MS)
        return text
    if kind == "select":
        pick = match_option(f["options"], value)
        if pick is None:
            raise ValueError(f"no option matches {value!r}")
        v = f["values"][f["options"].index(pick)] if f["values"] else ""
        if v:  # the value attribute is exact even when the label is decorated
            await loc.select_option(value=v, timeout=4000)
        else:
            await loc.select_option(label=pick, timeout=4000)
        return pick
    if kind == "buttons":
        pick = match_option(f["options"], value)
        if pick is None:
            raise ValueError(f"no button matches {value!r}")
        exact = re.compile(rf"^\s*{re.escape(pick)}\s*$")
        await loc.locator("button", has_text=exact).first.click(timeout=4000)
        return pick
    if kind == "checkbox":
        v = value.strip().lower()
        if v not in _YES | _NO:
            raise ValueError(f"a checkbox takes yes or no, not {value!r}")
        await loc.set_checked(v in _YES, timeout=4000)
        return "Yes" if v in _YES else "No"
    if kind == "combobox" and await loc.evaluate("e => e.readOnly === true"):
        await open_combobox(loc, page)
        chosen = await _choose_suggestion(target, page, value, False)
        if not chosen:
            await loc.press("Escape")
            raise ValueError(f"no option is {value!r}")
        await page.wait_for_timeout(SETTLE_MS)
        return chosen
    if kind == "combobox":
        place = _is_place(item)
        await loc.click(timeout=4000)
        await loc.fill("")
        typed = value.split(",")[0].strip() if place else value[:60]
        await loc.press_sequentially(typed, delay=30)
        await page.wait_for_timeout(SETTLE_MS)
        chosen = await _choose_suggestion(target, page, value, place)
        if chosen is None:
            await loc.press("Escape")
            raise ValueError(f"no suggestion is {value!r}")
        if not chosen:
            # No suggestions at all: a free-text field. NEVER press Enter (it
            # can submit the form); the read-back decides whether it kept the text.
            await loc.press("Tab")
        await page.wait_for_timeout(SETTLE_MS)
        return "" if place else chosen
    try:  # text / textarea
        await loc.fill(value, timeout=4000)
    except Exception:
        await loc.click(timeout=4000)
        await page.keyboard.type(value, delay=10)
    return ""


UPLOAD_SETTLE_MS = 1500
READBACK_SETTLE_MS = 500


async def read(target: Any, f: PortalField, file_name: str = "") -> str:
    if f["kind"] in ("radio", "checkboxes"):
        held = [opt for opt, sel in zip(f["options"], f["items"], strict=True)
                if await target.locator(sel).first.is_checked()]  # fmt: skip
        return "; ".join(held)
    loc = target.locator(f["selector"]).first
    got = str(await loc.evaluate(READ_JS) or "")
    if f["kind"] == "file" and not got and file_name:
        got = str(await loc.evaluate(FILE_SHOWN_JS, file_name) or "")
    return got.strip() if f["kind"] != "textarea" else got


def matches(got: str, want: str, f: PortalField, item: FieldPlan, phone: bool) -> bool:
    """Strict read-back: the form must hold exactly what was approved."""
    if f["kind"] == "file":
        return Path(want).name in [g.strip() for g in got.split(",")]
    if phone:
        return phone_matches(got, want)
    if f["kind"] == "combobox" and _is_place(item):
        return place_score(got, want) is not None
    if f["kind"] in ("select", "radio", "buttons", "checkbox", "checkboxes") or (
        f["kind"] == "combobox" and f["options"]
    ):
        held = sorted(norm_label(h) for h in got.split(";") if h.strip())
        return bool(held) and held == sorted(norm_label(w) for w in want.split(";") if w.strip())
    return text_matches(got, want)


# --------------------------------------------------------------------------
# One form
# --------------------------------------------------------------------------
async def fill_form(
    page: Any,
    url: str,
    plan: list[FieldPlan],
    *,
    allowed: tuple[str, ...],
    reveal: str | None = None,
    phone_intl: str = "",
    screenshot: Path | None = None,
    form_timeout_ms: int = 20_000,
    **_: Any,
) -> dict[str, Any]:
    """Open the form, fill it from `plan` (FieldPlan.id = field key), read
    everything back. Never submits. Same report shape as greenhouse.fill_form."""
    target, fields, why = await open_form(page, url, allowed, reveal=reveal,
                                          timeout_ms=form_timeout_ms)  # fmt: skip
    if why:
        return {"status": "refused", "url": url, "final_url": page.url, "reason": why}
    if not fields:
        return {"status": "problems", "url": url, "final_url": page.url, "fields": [],
                "problems": ["no application form on the page (posting closed?)"],
                "warnings": [], "unfilled": [], "page_errors": []}  # fmt: skip

    by_key = {f["key"]: f for f in fields}
    wanted: dict[str, str] = {}  # what each field must read back as
    notes: dict[str, str] = {}
    for item in plan:
        f = by_key.get(item["id"])
        if f is None:
            notes[item["id"]] = "no longer on the form"
            continue
        phone = item["kind"] == "phone" or item.get("source") == "facts:identity.phone"
        value = _one(item["value"])
        if phone and phone_intl and f["kind"] == "text":
            value = phone_intl
        wanted[item["id"]] = value
        try:
            chosen = await write(target, page, f, item, value)
            if chosen:
                wanted[item["id"]] = chosen
        except Exception as exc:
            notes[item["id"]] = f"could not be filled: {str(exc).splitlines()[0][:120]}"
        await page.wait_for_timeout(50)

    await page.wait_for_timeout(READBACK_SETTLE_MS)
    # LEARN: enumerate AGAIN before reading back: a re-render may have replaced
    # elements, and the tags of the first enumeration would point at nothing.
    target, fields = await find_form_target(page)
    by_key = {f["key"]: f for f in fields}
    results: list[FieldResult] = []
    problems: list[str] = []
    warnings: list[str] = []
    for item in plan:
        f = by_key.get(item["id"])
        want = wanted.get(item["id"], _one(item["value"]))
        if item["kind"] == "file":
            want = Path(str(item["value"])).name
        got, ok = "", False
        if f is not None:
            phone = item["kind"] == "phone" or item.get("source") == "facts:identity.phone"
            try:
                got = await read(target, f, want if f["kind"] == "file" else "")
                ok = item["id"] not in notes and matches(got, want, f, item, phone)
            except Exception as exc:
                why = str(exc).splitlines()[0][:120]
                notes.setdefault(item["id"], f"could not be read back: {why}")
        else:
            notes.setdefault(item["id"], "no longer on the form")
        note = notes.get(item["id"], "" if ok else "the form holds something else")
        results.append(FieldResult(id=item["id"], label=item["label"], wanted=want, got=got,
                                   ok=ok, note="" if ok else note))  # fmt: skip
        if not ok:
            line = f"{item['label']}: {note}" + (f" (holds {got[:40]!r})" if got else "")
            (warnings if item["voluntary"] else problems).append(line)

    planned = {i["id"] for i in plan}
    unfilled = []
    for f in fields:
        if not f["required"] or f["key"] in planned:
            continue
        try:
            got = await read(target, f)
        except Exception:
            got = ""
        if not got.strip() or (f["kind"] == "checkbox" and got == "No"):
            unfilled.append({"id": f["key"], "label": f["label"] or f["key"], "planned": False})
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
        "fields": results,
        "problems": problems,
        "warnings": warnings,
        "unfilled": unfilled,
        "page_errors": [],
        "screenshot": shot,
    }


# --------------------------------------------------------------------------
# Submitting (M6b protocol): only ever called by apply/submit.py
# --------------------------------------------------------------------------
SUBMIT_RE = re.compile(
    r"^\s*(submit( (my |your |the )?(application|form))?( now)?|submit & apply|"
    r"apply( now| for this (job|position|role))?|send( (my |your |the )?application)?|"
    r"complete( (my |your |the )?application)?|finish( application)?)\s*[.!>»→]*\s*$",
    re.I,
)  # fmt: skip
# Only when no label matches SUBMIT_RE: it must START with a submit phrase and
# carry no word that makes it another action ("Do not submit" never qualifies).
SUBMIT_CONTAINS_RE = re.compile(
    r"^\s*(submit|apply|send (my |your |the )?application|complete (my |your |the )?application|"
    r"finish)\b(?!.*\b(later|draft|cancel|linkedin|indeed|google|not|without)\b).{0,60}$",
    re.I | re.S)  # fmt: skip
BUTTONS = ("button[type=submit], input[type=submit]", "button, [role=button], input[type=button]")


async def _label(b: Any) -> str:
    for attr in (None, "value", "aria-label"):
        try:
            t = await b.inner_text(timeout=500) if attr is None else await b.get_attribute(attr)
        except Exception:
            continue
        t = re.sub(r"\s+", " ", t or "").strip()
        if t:
            return t
    return ""


async def find_submit(target: Any) -> Any | None:
    """The first visible button fully labelled like a submit; else one that starts so."""
    cands = []
    for sel in BUTTONS:
        loc = target.locator(sel)
        for i in range(min(await loc.count(), 60)):
            b = loc.nth(i)
            if label := await _label(b):
                cands.append((label, b))
    for pat in (SUBMIT_RE, SUBMIT_CONTAINS_RE):
        for label, b in cands:
            try:
                if pat.match(label) and await b.is_visible():
                    return b
            except Exception:
                continue
    return None


async def submit_button(page: Any) -> Any:
    """The form's submit button, visible and enabled; raises otherwise (BEFORE any
    click, so nothing can have been sent)."""
    target, _ = await find_form_target(page)
    btn = await find_submit(target)
    if btn is None:
        raise RuntimeError("no submit button found")
    if not await btn.is_enabled():
        raise RuntimeError("the submit button is disabled")
    return btn


EXTRA_CONFIRM = re.compile(
    r"application success|application (has been |was )?(successfully )?(submitted|sent|received)|"
    r"you.ve applied|thanks for your (application|interest)|"
    # Ashby (seen live at CUBE): "Success · Your application was successfully submitted."
    r"successfully submitted|submission (was )?successful",
    re.I,
)


async def confirmation(page: Any) -> tuple[bool, str]:
    """(confirmed?, the last text seen) on the page or in any of its frames."""
    text = ""
    for frame in page.frames:
        try:
            body = await frame.inner_text("body", timeout=2000)
        except Exception:
            continue
        low = body.lower()
        if any(t in low for t in CONFIRM_TEXTS) or EXTRA_CONFIRM.search(body):
            return True, body.strip()[-1200:]
        if frame is page.main_frame:
            text = body.strip()[-1200:]
    return False, text


# The site's own "you can't submit this yet" after the click (seen live on Ashby:
# "Your form needs corrections · Missing entry for required field: ...").
FORM_ERROR = re.compile(
    r"your form needs corrections|missing entry for required field|"
    r"please (?:correct|fix) the (?:following )?errors?|"
    r"please (?:complete|fill (?:in|out)) (?:all )?(?:the )?required fields|"
    r"there (?:was|were) (?:an |some )?errors? (?:with|in) your (?:application|submission)",
    re.I,
)


def form_error(text: str) -> str:
    """The error banner's words ('' if none): its line and the two after it."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    for i, line in enumerate(lines):
        if FORM_ERROR.search(line):
            return " · ".join(lines[i : i + 3])[:300]
    return ""


async def page_error(page: Any) -> str:
    for frame in page.frames:
        try:
            body = await frame.inner_text("body", timeout=2000)
        except Exception:
            continue
        if err := form_error(body):
            return err
    return ""


async def wait_outcome(page: Any, timeout_s: float) -> tuple[str, str]:
    """After a click: ("confirmed" | "form_error" | "none", page text or the
    site's error). Codes are Greenhouse-only.

    LEARN: a "form_error" ends the wait at once. It is shown to you, not acted
    on: you still answer "did it go through?" (ADR-030), now knowing why not."""
    waited, text = 0.0, ""
    while waited <= timeout_s:
        ok, text = await confirmation(page)
        if ok:
            return "confirmed", text
        if waited >= 1.0 and (err := await page_error(page)):
            return "form_error", err
        await page.wait_for_timeout(500)
        waited += 0.5
    return "none", text


async def enter_code(page: Any, code: str) -> None:
    raise RuntimeError("security codes are only handled on Greenhouse forms")
