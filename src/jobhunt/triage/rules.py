"""Deterministic gates: work mode, years of experience, keyword stack score, and
the location/country/sponsorship checks. No model calls; every decision carries
evidence a human can audit.

Ported from the old repo's jh/rules.py with one generalisation: the old code
hard-coded one country as the candidate's home. Here "home" comes from settings
([triage.gates] home_names / home_places), so the same rules work for anyone;
with no home configured, the location gates are simply off.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

from jobhunt.core.settings import TriageGates, TriageSettings

# --------------------------------------------------------------------------
# Work mode
# --------------------------------------------------------------------------
STRONG_REMOTE = [
    r"work\s*mode\s*[:\-]\s*remote",
    r"job\s*type\s*[:\-]\s*remote",
    r"\bfully\s+remote\b",
    r"\b100%\s+remote\b",
    r"\bremote[\s-]first\b",
    r"\bwork\s+from\s+home\b",
    r"\bremote\s+(?:position|role|job|opportunity)\b",
    r"\b(?:this|the)\s+(?:role|position|job)\s+is\s+(?:fully\s+)?remote\b",
    r"\bremote\s+within\s+(?:the\s+)?[a-z]+\b",  # "remote within <country>"
    r"\bremote\s*\([a-z ]+\)",  # "remote (<country>)"
    r"\blocation\s*[:\-]\s*remote\b",
]
STRONG_ONSITE = [
    r"work\s*from\s+(?:the\s+)?office",
    r"\bon-?site\s+only\b",
    r"\bonsite\s+(?:role|position|job)\b",
    r"\bin-?office\b",
    r"\bhybrid\s+(?:work|working|role|position|model|arrangement|setup)\b",
    r"\b(?:work|role|position|model)\s+is\s+hybrid\b",
    r"\b\d+\s+days?\s+(?:a|per)\s+week\s+in\s+(?:the\s+)?office\b",
    r"\brelocation\s+(?:is\s+)?(?:required|mandatory)\b",
    r"\bmust\s+be\s+(?:based|located|residing)\s+in\b",
]
# Bare tokens decide only when nothing stronger is present. "remote sensing /
# monitoring / patient / access / support" is a domain, not a work mode.
WEAK_REMOTE = [
    r"\bremote\b(?![\s-]+(?:sensing|monitoring|patient|access|support)\b)",
    r"\bwork\s+remotely\b",
    r"\bwfh\b",
]
WEAK_ONSITE = [r"\bhybrid\b", r"\bon-?site\b", r"\bonsite\b", r"\bfrom\s+office\b"]
NEGATED_REMOTE = [
    r"\bnot\s+(?:a\s+)?remote\b",
    r"\bno\s+remote\b",
    r"\bremote\s+(?:is\s+)?not\b",
    r"\bremote\s+work\s+is\s+not\b",
]
WM_CONFLICT_PREFIX = "both remote and onsite language"
REMOTE_ONLY_SOURCES = {"remotive", "remoteok", "jobicy"}  # feeds that list remote jobs only
_ANYWHERE_RE = re.compile(r"\b(?:remote|anywhere|worldwide|global|apac|asia)\b", re.I)


def _snippet(text: str, start: int, end: int, pad: int = 70) -> str:
    return re.sub(r"\s+", " ", text[max(0, start - pad) : end + pad]).strip()


def _find(patterns: list[str], text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for p in patterns for m in re.finditer(p, text, re.I)]


def classify_work_mode(jd: str, location: str = "") -> tuple[str, str]:
    """(remote | onsite | unknown, evidence).

    Strong statements win; bare mentions decide only when nothing stronger
    exists. Contradictory strong signals are "unknown" rather than a guess:
    applying to an on-site role by mistake is a wasted application.
    """
    text = jd or ""
    loc = (location or "").lower()
    negated = _find(NEGATED_REMOTE, text)

    def not_negated(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
        # Fixed in the port: "this is not a remote role" used to count as a
        # STRONG remote signal ("remote role") and win before negations were read.
        return [(s, e) for s, e in spans if not any(ns <= s < ne for ns, ne in negated)]

    strong_rem = not_negated(_find(STRONG_REMOTE, text))
    strong_ons = _find(STRONG_ONSITE, text)
    weak_rem = not_negated(_find(WEAK_REMOTE, text))
    weak_ons = _find(WEAK_ONSITE, text)

    # a location field that literally says remote is the strongest signal
    if "remote" in loc:
        if not strong_ons:
            return "remote", f"location field: {location}"
        strong_rem = strong_rem or [(0, 0)]

    if strong_rem and strong_ons:
        s, e = strong_ons[0]
        return "unknown", f"{WM_CONFLICT_PREFIX}: {_snippet(text, s, e)}"
    for found, mode in ((strong_rem, "remote"), (strong_ons, "onsite"), (negated, "onsite")):
        if found:
            s, e = found[0]
            return mode, _snippet(text, s, e)
    if weak_ons and not weak_rem:
        s, e = weak_ons[0]
        return "onsite", _snippet(text, s, e)
    if weak_rem and not weak_ons:
        s, e = weak_rem[0]
        return "remote", _snippet(text, s, e)
    if weak_rem and weak_ons:
        s, e = weak_ons[0]
        return "unknown", f"{WM_CONFLICT_PREFIX}: {_snippet(text, s, e)}"
    return "unknown", "no work-mode statement in the posting"


# --------------------------------------------------------------------------
# Years of experience
# --------------------------------------------------------------------------
_YEARS = re.compile(
    r"(\d{1,2})\s*(?:[-–—]|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)"
    r"|(\d{1,2})\s*\+\s*(?:years?|yrs?)"
    r"|(?:minimum(?:\s+of)?|at\s+least|over|more\s+than)\s+(\d{1,2})\s*(?:years?|yrs?)",
    re.I,
)
_PLAIN_YEARS = re.compile(r"(\d{1,2})\s*(?:years?|yrs?)", re.I)
# A plain "N years" is a requirement only with an experience word a few words
# away in the same sentence ("5 years of experience"), not "12 years of history".
_EXP_WORD = re.compile(r"\b(?:experience|exp|relevant|hands[\s-]?on)\b", re.I)
_WINDOW_WORDS = 4


def _near_experience_word(text: str, start: int, end: int) -> bool:
    before = re.split(r"[.;!?\n]", text[max(0, start - 80) : start])[-1]
    after = re.split(r"[.;!?\n]", text[end : end + 80])[0]
    window = " ".join(before.split()[-_WINDOW_WORDS:] + after.split()[:_WINDOW_WORDS])
    return bool(_EXP_WORD.search(window))


def required_years(jd: str) -> tuple[int | None, int | None, str]:
    """Strictest stated requirement as (min, max, evidence). "3 years ML, 8 years
    data" is an 8-year role: the highest minimum wins."""
    text = jd or ""
    reqs: list[tuple[int, int]] = []
    evidence = ""
    for m in _YEARS.finditer(text):
        if m.group(1):
            lo, hi = int(m.group(1)), int(m.group(2))
        elif m.group(3):
            lo = hi = int(m.group(3))
        else:
            lo = hi = int(m.group(4))
        if 1 <= lo <= 15:
            reqs.append((lo, hi))
            if not evidence or lo >= max(r[0] for r in reqs):
                evidence = _snippet(text, m.start(), m.end())
    for m in _PLAIN_YEARS.finditer(text):
        n = int(m.group(1))
        if not _near_experience_word(text, m.start(), m.end()):
            continue
        if 1 <= n <= 15 and not any(lo <= n <= hi for lo, hi in reqs):
            reqs.append((n, n))
            evidence = evidence or _snippet(text, m.start(), m.end())
    if not reqs:
        return None, None, ""
    return max(r[0] for r in reqs), max(r[1] for r in reqs), evidence


# --------------------------------------------------------------------------
# Keyword stack score
# --------------------------------------------------------------------------
def _term_in(term: str, text: str) -> bool:
    """Whole-term match, also for terms with punctuation (".net", "ci/cd")."""
    return re.search(rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9])", text) is not None


def score_stack(jd: str, gates: TriageGates) -> tuple[float, dict[str, float]]:
    """score_base + matched weights + matched negative weights, clamped to 0..10.
    Presence-only, whole-word ("rag" never hits "storage", "java" never hits
    "javascript"). Returns the matched terms as evidence."""
    text = (jd or "").lower()
    matched = {k: w for k, w in gates.weights.items() if w and _term_in(k, text)}
    for k, w in gates.negative_weights.items():
        if w and _term_in(k, text):
            matched[k] = -abs(float(w))
    raw = gates.score_base + sum(matched.values())
    return round(max(0.0, min(10.0, raw)), 1), matched


# --------------------------------------------------------------------------
# Countries and sponsorship
# --------------------------------------------------------------------------
# An explicit list, never a substring test. "home" names are removed from it.
COUNTRY_NAMES = [
    "united states of america", "united states", "america", "united kingdom", "great britain",
    "england", "scotland", "wales", "northern ireland", "canada", "brazil", "brasil", "mexico",
    "argentina", "chile", "colombia", "peru", "uruguay", "venezuela", "ecuador", "costa rica",
    "panama", "dominican republic", "puerto rico", "germany", "france", "spain", "portugal",
    "italy", "netherlands", "belgium", "luxembourg", "ireland", "switzerland", "austria",
    "poland", "czech republic", "czechia", "slovakia", "hungary", "romania", "bulgaria",
    "greece", "croatia", "serbia", "ukraine", "lithuania", "latvia", "estonia", "finland",
    "sweden", "norway", "denmark", "iceland", "turkey", "russia", "israel", "egypt", "morocco",
    "nigeria", "kenya", "south africa", "ghana", "saudi arabia", "united arab emirates",
    "uae", "dubai", "qatar", "kuwait", "bahrain", "oman", "jordan", "pakistan", "bangladesh",
    "sri lanka", "nepal", "china", "hong kong", "taiwan", "japan", "south korea", "korea",
    "singapore", "malaysia", "indonesia", "thailand", "vietnam", "philippines", "australia",
    "new zealand", "india", "europe", "emea", "latam", "north america", "latin america",
]  # fmt: skip
# Abbreviations are ambiguous in running text ("tell us"): capitals only, except
# in short location fields. Each maps to the country it stands for.
ABBREVIATIONS = {
    "USA": "united states", "US": "united states", "U.S.A.": "united states",
    "U.S.": "united states", "UK": "united kingdom", "U.K.": "united kingdom",
    "EU": "europe", "UAE": "united arab emirates",
}  # fmt: skip

SPONSOR_REFUSED_RE = re.compile(
    "|".join(
        [
            r"\bno\s+(?:visa\s+|work\s+)?sponsorship\b",
            r"\b(?:unable|not\s+able)\s+to\s+(?:sponsor|offer\s+(?:visa\s+)?sponsorship"
            r"|provide\s+(?:visa\s+)?sponsorship)\b",
            r"\b(?:cannot|can\s*not|can't|won't|will\s+not)\s+(?:\w+\s+)?sponsor\b",
            r"\bwithout\s+(?:\w+\s+){0,2}sponsorship\b",
            r"\b(?:do|does|did)\s*n[o']?t\s+(?:\w+\s+)?sponsor\b",
            r"\b(?:do|does|did)\s+not\s+(?:\w+\s+)?sponsor\b",
            r"\bnot\s+(?!only\b)(?:\w+\s+)?(?:sponsor|sponsoring)\b",
            r"\bsponsorship\s*[:\-]?\s*(?:is\s+)?(?:not\s+(?:available|offered|provided|possible)"
            r"|unavailable)\b",
            r"\b(?:not|never)\s+(?:now\s+or\s+in\s+the\s+future\s+)?(?:require|need)s?\s+"
            r"(?:visa\s+|work\s+)?sponsorship\b",
            r"\bnot\s+eligible\s+for\s+(?:visa\s+)?sponsorship\b",
        ]
    ),
    re.I,
)
SPONSOR_OFFERED_RE = re.compile(
    "|".join(
        [
            r"\bvisa\s+sponsorship\b",
            r"\bwe\s+(?:do\s+)?sponsor\s+(?:work\s+)?visas?\b",
            r"\bsponsorship\s+(?:is\s+)?(?:available|offered|provided)\b",
            r"\b(?:willing|able|happy|open)\s+to\s+sponsor\b",
            r"\bsponsor(?:s|ing)?\s+(?:\w+\s+)?work\s+authori[sz]ation\b",
            r"\bh-?1b\s+(?:transfers?|sponsorship)\b",
            r"\brelocation\s+and\s+visa\s+(?:support|assistance|sponsorship)\b",
            r"\bvisa\s+(?:support|assistance)\b",
        ]
    ),
    re.I,
)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")


def sponsorship_evidence(jd: str) -> tuple[str, list[str], list[str]]:
    """("refused" | "offered" | "silent", refused sentences, offered sentences).
    Any refusal wins over an offer elsewhere: the stricter statement binds."""
    refused: list[str] = []
    offered: list[str] = []
    for sent in _SENTENCE_SPLIT.split(jd or ""):
        sent = re.sub(r"\s+", " ", sent).strip()
        if not sent:
            continue
        if SPONSOR_REFUSED_RE.search(sent):
            refused.append(sent[:220])
        if SPONSOR_OFFERED_RE.search(sent):
            offered.append(sent[:220])
    offered = [o for o in offered if o not in refused]
    return ("refused" if refused else "offered" if offered else "silent"), refused, offered


# --------------------------------------------------------------------------
# Compiled configuration
# --------------------------------------------------------------------------
def _alternation(fragments: Iterable[str]) -> str:
    return "|".join(f"(?:{f})" for f in fragments if f and f.strip())


def _fragments_re(fragments: Iterable[str]) -> re.Pattern[str] | None:
    body = _alternation(fragments)
    return re.compile(body, re.I) if body else None


def _words_re(words: Iterable[str]) -> re.Pattern[str] | None:
    """Whole words/phrases; a space in a phrase matches any whitespace."""
    escaped = [
        re.escape(w.strip().lower()).replace(r"\ ", r"\s+")
        for w in sorted({w for w in words if w and w.strip()}, key=len, reverse=True)
    ]
    return (
        re.compile(r"(?<![a-z0-9])(?:" + "|".join(escaped) + r")(?![a-z0-9])", re.I)
        if escaped
        else None
    )


@dataclass(frozen=True)
class GateConfig:
    """TriageGates compiled once per run (regexes) plus a version stamp."""

    gates: TriageGates
    version: str
    title_include: re.Pattern[str] | None
    title_exclude: re.Pattern[str] | None
    title_leadership: re.Pattern[str] | None
    home_name_re: re.Pattern[str] | None  # "india"
    home_place_re: re.Pattern[str] | None  # "bengaluru", "karnataka", ...
    location_ok_re: re.Pattern[str] | None  # remote words + home names
    onsite_ok_re: re.Pattern[str] | None
    foreign_place_re: re.Pattern[str] | None
    staffing_re: re.Pattern[str] | None
    country_re: re.Pattern[str] | None  # foreign countries (full names)
    abbr_cs_re: re.Pattern[str] | None  # foreign abbreviations, capitals only
    abbr_ci_re: re.Pattern[str] | None  # ... any case (short location fields)
    jd_abbr_re: re.Pattern[str] | None  # ... capitals, without a bare "US"
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def country_gates(self) -> bool:
        return self.home_name_re is not None

    @classmethod
    def from_settings(cls, triage: TriageSettings) -> GateConfig:
        g = triage.gates
        home = {n.strip().lower() for n in g.home_names if n.strip()}
        foreign = [c for c in COUNTRY_NAMES if c not in home]
        abbrs = [a for a, country in ABBREVIATIONS.items() if country not in home]

        def abbr_re(items: list[str], flags: int) -> re.Pattern[str] | None:
            if not items:
                return None
            body = "|".join(re.escape(a) for a in sorted(items, key=len, reverse=True))
            return re.compile(rf"(?<![A-Za-z0-9])(?:{body})(?![A-Za-z0-9])", flags)

        staffing = _alternation(g.staffing_patterns)
        return cls(
            gates=g,
            # Any settings change (gates OR llm thresholds) re-triages decided jobs;
            # cached LLM answers make that cheap.
            version=hashlib.sha256(triage.model_dump_json().encode()).hexdigest()[:12],
            title_include=_fragments_re(g.title_include),
            title_exclude=_fragments_re(g.title_exclude),
            title_leadership=_fragments_re(g.title_leadership),
            home_name_re=_words_re(home),
            home_place_re=_words_re(g.home_places),
            location_ok_re=_words_re([*g.remote_words, *home]),
            onsite_ok_re=_words_re(g.onsite_ok_places),
            foreign_place_re=_fragments_re(g.foreign_place_patterns),
            staffing_re=re.compile(rf"^(?:{staffing})\b", re.I) if staffing else None,
            country_re=_words_re(foreign) if home else None,
            abbr_cs_re=abbr_re(abbrs, 0) if home else None,
            abbr_ci_re=abbr_re(abbrs, re.I) if home else None,
            jd_abbr_re=abbr_re([a for a in abbrs if a != "US"], 0) if home else None,
        )

    # -- location helpers ---------------------------------------------------
    def names_home(self, text: str) -> bool:
        return bool(self.home_name_re and self.home_name_re.search(text or ""))

    def home_place(self, text: str) -> bool:
        return bool(self.home_place_re and self.home_place_re.search(text or ""))

    def onsite_ok_place(self, text: str) -> str:
        m = self.onsite_ok_re.search(text or "") if self.onsite_ok_re else None
        return m.group(0) if m else ""

    def foreign_country(self, text: str, *, loose_abbr: bool = False) -> str | None:
        if not text or self.country_re is None:
            return None
        abbr = self.abbr_ci_re if loose_abbr else self.abbr_cs_re
        m = self.country_re.search(text) or (abbr.search(text) if abbr else None)
        return m.group(0) if m else None

    def jd_foreign_countries(self, jd: str) -> list[str]:
        """Distinct foreign countries named in a JD, in order of first mention."""
        if self.country_re is None:
            return []
        hits = list(self.country_re.finditer(jd or ""))
        if self.jd_abbr_re:
            hits += list(self.jd_abbr_re.finditer(jd or ""))
        out: list[str] = []
        for m in sorted(hits, key=lambda m: m.start()):
            if m.group(0).lower() not in (x.lower() for x in out):
                out.append(m.group(0))
        return out


# --------------------------------------------------------------------------
# Evidence and the gate
# --------------------------------------------------------------------------
@dataclass
class Evidence:
    work_mode: str
    work_evidence: str
    years_min: int | None
    years_max: int | None
    year_evidence: str
    stack_score: float
    stack_terms: dict[str, float]


def gather_evidence(job: dict[str, Any], cfg: GateConfig) -> Evidence:
    jd = job.get("jd") or ""
    mode, mode_ev = classify_work_mode(jd, job.get("location", ""))
    lo, hi, years_ev = required_years(jd)
    score, terms = score_stack(jd, cfg.gates)
    return Evidence(mode, mode_ev, lo, hi, years_ev, score, terms)


Verdict = Literal["pass", "skip", "needs_me"]
NEEDS_ME_PRECEDENCE = [
    "workmode_conflict",
    "sponsorship_offered_foreign",
    "jd_foreign_only",
    "workmode_unclear",
    "staffing_employer",
    "leadership_title",
]


@dataclass
class GateResult:
    verdict: Verdict
    code: str
    reasons: list[str]


def title_gate(title: str, cfg: GateConfig) -> GateResult | None:
    """The cheap first check (title only). None = the title passes."""
    if cfg.title_include and not cfg.title_include.search(title or ""):
        return GateResult("skip", "title_not_target", ["title not in target set"])
    if cfg.title_exclude and cfg.title_exclude.search(title or ""):
        return GateResult("skip", "title_excluded", ["title excluded"])
    return None


def _presumed_onsite(job: dict[str, Any], ev: Evidence, cfg: GateConfig) -> tuple[bool, list[str]]:
    """Would a posting with no work-mode statement be presumed on-site?"""
    loc = job.get("location", "") or ""
    city = cfg.home_place(loc)
    signals = [
        f"city named: {'yes' if city else 'no'} ({loc})",
        f"location remote signal: {'present' if _ANYWHERE_RE.search(loc) else 'absent'}",
        f"remote-only source: {'yes' if job.get('source') in REMOTE_ONLY_SOURCES else 'no'}",
    ]
    yes = (
        city
        and ev.work_mode == "unknown"
        and not _ANYWHERE_RE.search(loc)
        and job.get("source") not in REMOTE_ONLY_SOURCES
    )
    return yes, signals


def _jd_eligibility(job: dict[str, Any], cfg: GateConfig) -> tuple[str, str]:
    """For a location that does not settle eligibility ("Remote", "Anywhere"):
    does the JD restrict it to other countries? -> ("skip"|"needs_me"|"ok", evidence)"""
    loc = job.get("location", "") or ""
    jd = job.get("jd", "") or ""
    if cfg.names_home(loc) or cfg.names_home(jd) or cfg.home_place(loc):
        return "ok", ""
    if cfg.onsite_ok_place(loc) or cfg.foreign_country(loc, loose_abbr=True):
        return "ok", ""  # a home city, or a foreign location (the location checks own it)
    named = cfg.jd_foreign_countries(jd)
    if not named:
        return "ok", ""
    verdict, refused, _offered = sponsorship_evidence(jd)
    where = ", ".join(named[:4])
    if verdict == "refused":
        ev = " | ".join(f'refused: "{x}"' for x in refused[:2])
        return "skip", f"remote_foreign_jd: location {loc or '?'}; JD names {where}; {ev}"
    return "needs_me", f"jd_foreign_only: location {loc or '?'}; JD names only {where}"


def gate(job: dict[str, Any], ev: Evidence, cfg: GateConfig) -> GateResult:
    """("pass" | "skip" | "needs_me", primary reason code, reasons).

    Hard reasons come first and each returns "skip", so a job reaches
    "needs_me" only if it would otherwise pass. Several needs_me reasons are
    collected; NEEDS_ME_PRECEDENCE picks the primary code.
    """
    g = cfg.gates
    title = job.get("title", "") or ""
    company = job.get("company", "") or ""
    loc = job.get("location", "") or ""
    ll = loc.lower()
    needs: list[tuple[str, str]] = []
    notes: list[str] = []

    if early := title_gate(title, cfg):
        return early

    if cfg.country_gates:
        # "Remote - USA" is remote, but not for you unless it offers sponsorship.
        # Changed in the port: a foreign CITY counts too ("San Francisco, Remote"
        # passed the old rules, which only looked for country names here).
        if "remote" in ll and not cfg.names_home(ll):
            place = cfg.foreign_place_re.search(loc) if cfg.foreign_place_re else None
            fc = cfg.foreign_country(loc, loose_abbr=True) or (place.group(0) if place else None)
            if fc:
                spons, refused, offered = sponsorship_evidence(job.get("jd", ""))
                if spons == "refused":
                    ev_text = " | ".join(f'refused: "{x}"' for x in refused)
                    return GateResult(
                        "skip",
                        "foreign_no_sponsorship",
                        [f"remote role names {fc} ({loc}); {ev_text}"],
                    )
                if spons == "silent":
                    return GateResult(
                        "skip",
                        "remote_foreign",
                        [f"remote role names {fc} ({loc}); no sponsorship statement"],
                    )
                needs.append(
                    (
                        "sponsorship_offered_foreign",
                        f"remote role names {fc} ({loc}); "
                        + " | ".join(f'offered: "{x}"' for x in offered),
                    )
                )
        # A home-city match never rescues a location naming a foreign country
        # or state ("Pune, Michigan, USA").
        named_foreign = bool(
            cfg.foreign_country(loc, loose_abbr=True)
            or (cfg.foreign_place_re and cfg.foreign_place_re.search(loc))
        )
        if named_foreign and "remote" not in ll and not cfg.names_home(ll):
            return GateResult(
                "skip", "foreign_onsite_location", [f"foreign on-site location: {loc}"]
            )
        location_ok = bool(cfg.location_ok_re and cfg.location_ok_re.search(ll))
        if not cfg.home_place(ll) and not cfg.onsite_ok_place(loc) and not location_ok:
            return GateResult(
                "skip", "location_ineligible", [f"location not home/remote eligible: {loc}"]
            )
        jd_verdict, jd_ev = _jd_eligibility(job, cfg)
        if jd_verdict == "skip":
            return GateResult("skip", "remote_foreign_jd", [jd_ev])
        if jd_verdict == "needs_me":
            needs.append(("jd_foreign_only", jd_ev))

    if g.remote_required and ev.work_mode == "onsite":
        city = cfg.onsite_ok_place(loc)
        if not city:
            code = "onsite_city_out_of_scope" if cfg.onsite_ok_re else "onsite_workmode"
            return GateResult("skip", code, [f"on-site/hybrid: {ev.work_evidence[:120]}"])
        notes.append(f"onsite_local: on-site role in scope ({city}); {ev.work_evidence[:100]}")

    if g.max_years and ev.years_min and ev.years_min > g.max_years:
        return GateResult(
            "skip",
            "years_exceed",
            [f"requires {ev.years_min}+ yrs (you have {g.max_years}): {ev.year_evidence[:120]}"],
        )

    if ev.stack_score < g.min_stack_score:
        return GateResult(
            "skip",
            "score_below_floor",
            [f"keyword score {ev.stack_score} below {g.min_stack_score}"],
        )

    is_staffing = bool(cfg.staffing_re and cfg.staffing_re.search(company))
    if is_staffing and g.remote_required and g.services_policy == "skip":
        return GateResult("skip", "staffing_employer", [f"staffing/consulting employer: {company}"])

    if g.remote_required and ev.work_mode == "unknown":
        if ev.work_evidence.startswith(WM_CONFLICT_PREFIX):
            needs.append(("workmode_conflict", f"work mode conflict: {ev.work_evidence[:120]}"))
        else:
            presumed, signals = _presumed_onsite(job, ev, cfg)
            if presumed and g.workmode_default == "presume_onsite":
                city = cfg.onsite_ok_place(loc)
                if not city:
                    return GateResult("skip", "workmode_presumed_onsite", ["; ".join(signals)])
                notes.append(f"presumed_onsite_local: {city}, no work-mode statement")
            else:
                needs.append(("workmode_unclear", f"work mode unclear: {ev.work_evidence[:120]}"))

    if is_staffing and g.services_policy == "needs_me":
        needs.append(("staffing_employer", f"staffing/consulting employer: {company}"))
    elif is_staffing:
        notes.append(f"staffing/consulting employer (allowed): {company}")

    if cfg.title_leadership and cfg.title_leadership.search(title):
        scope = f"exceeds {g.max_years} yrs of IC experience" if g.max_years else "leadership"
        needs.append(("leadership_title", f"leadership-scope title ({title}): {scope}"))

    if not needs:
        return GateResult("pass", "pass", notes)
    codes = [c for c, _ in needs]
    primary = next(c for c in NEEDS_ME_PRECEDENCE if c in codes)
    return GateResult("needs_me", primary, [t for _, t in needs] + notes)
