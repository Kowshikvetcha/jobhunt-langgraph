"""Deterministic answers from your confirmed facts (ported from the old repo's
jh/apply.py: resolve_label, _pay_answer, _legal_fact, match_label; jh/skills.py).

`resolve()` returns one of:
  Resolved(answer, source) — a rule answered from data/facts.toml or the job;
  Ask(why)                 — a SENSITIVE question (legal, salary, EEO, an
                             unlisted skill) whose fact is missing or does not
                             fit: it goes to you. The saved-answer bank may only
                             answer it with an exact match, and an LLM never does;
  None                     — no rule applies: try the bank, then the LLM.

Never guesses: an empty fact, an unknown jurisdiction, an unknown currency or
an answer that fits none of the options is Ask, not a best effort. One
exception, for plain facts only: a value no option names takes the form's own
"Other" option (`other_option`): Kochi, offered "Bengaluru" or "Other".
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from typing import Any

from jobhunt.answers.dates import to_date
from jobhunt.answers.facts import Facts
from jobhunt.answers.questions import Question
from jobhunt.triage.rules import GateConfig

RESUME = "__RESUME__"
CONSENT = "__CONSENT__"
DECLINE = "__DECLINE__"


@dataclass
class Resolved:
    answer: str
    source: str
    detail: str = ""


@dataclass
class Ask:
    why: str
    sensitive: bool = True
    category: str = field(default="")


Outcome = Resolved | Ask | None


def norm_label(s: str) -> str:
    s = (s or "").lower().replace(" ", " ").replace("*", "")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# --------------------------------------------------------------------------
# categories
# --------------------------------------------------------------------------
EEO_RE = re.compile(r"gender|\bsex\b|veteran|disab|\brace\b|ethnic|hispanic|latino")
LEGAL_RE = re.compile(
    r"authori[sz]|sponsor|\bvisas?\b|citizen|work\s+permit|work\s+eligib|right\s+to\s+work|"
    r"clearance|criminal|convict|non\s?compete|legally"
)
PAY_RE = re.compile(r"\b(salary|ctc|compensation|remuneration|pay|lpa)\b")
REFERRAL_RE = re.compile(r"how\s+did\s+you\s+(?:hear|learn|find)\b")
CONSENT_RE = re.compile(
    r"privacy\s+(?:policy|notice|statement)|confidential\s+information|"
    r"\bterms?\s+(?:and\s+)?conditions?\b|accept\s+(?:the\s+)?terms?\b|read\s+and\s+accept|"
    r"\backnowledg"
)

IDENTITY_RULES: list[tuple[str, str]] = [
    (r"^preferred\s*(first\s*)?name", "preferred_name"),
    (r"^(legal\s*)?first\s*name", "first_name"),
    (r"^(legal\s*)?last\s*name|^surname", "last_name"),
    (r"^full\s*name|^(your\s+)?name$|^(?:full\s+)?legal\s+(?:full\s+)?name\b|"
     r"^name\s+first\s+(?:and\s+)?last", "full_name"),
    (r"^e\s?mail", "email"),
    (r"phone|mobile\s*(number|no)", "phone"),
    (r"linkedin", "linkedin"),
    (r"github", "github"),
    (r"portfolio|personal\s*(web)?site|^website", "website"),
    (r"current\s+location|location\s+city|^city$|candidate\s+location|^location$|"
     r"where\s+do\s+you\s+(?:currently\s+)?(?:live|reside)|^current\s+city|city\s+of\s+residence",
     "location"),
    (r"^country$|country\s+of\s+residence", "country"),
    (r"^state$|state\s+province|^province", "state"),
]  # fmt: skip

SOURCE_REFERRAL = {
    "greenhouse": "Company website", "lever": "Company website", "ashby": "Company website",
    "workable": "Company website", "smartrecruiters": "Company website",
    "recruitee": "Company website", "breezy": "Company website",
    "remotive": "Remotive", "remoteok": "Remote OK", "jobicy": "Jobicy", "naukri": "Naukri",
}  # fmt: skip


# --------------------------------------------------------------------------
# helpers ported from the old resolvers
# --------------------------------------------------------------------------
def _jurisdiction(label: str, job: dict[str, Any], cfg: GateConfig) -> str | None:
    """ "home" | "foreign" | None (unknown: ask). A country named in the question
    wins over the job's location; both named is ambiguous."""
    foreign, home = cfg.foreign_country(label), cfg.names_home(label)
    if foreign and home:
        return None
    if foreign:
        return "foreign"
    if home:
        return "home"
    loc = job.get("location") or ""
    f2 = cfg.foreign_country(loc, loose_abbr=True)
    h2 = cfg.names_home(loc) or cfg.home_place(loc)
    if f2 and h2:
        return None
    return "foreign" if f2 else "home" if h2 else None


def _currency_codes(text: str) -> set[str]:
    t = (text or "").lower()
    codes = set(re.findall(r"\b(usd|inr|eur|gbp|cad|aud|sgd|aed|chf|jpy)\b", t))
    if "$" in t or "dollar" in t:
        codes.add("usd")
    if re.search(r"rupee|\blpa\b|lakh|₹", t):
        codes.add("inr")
    if "€" in t or "euro" in t:
        codes.add("eur")
    if "£" in t:
        codes.add("gbp")
    return codes


def _pay(label: str, n: str, facts: Facts, job: dict, cfg: GateConfig) -> Outcome:
    """Each salary question reads exactly ONE fact. Ambiguous wording, an unknown
    jurisdiction or a currency mismatch asks you; never converts or falls back."""
    s = facts.salary
    current = bool(re.search(r"\b(current|present|existing|last drawn)\b", n))
    expected = bool(
        re.search(
            r"\b(expect\w*|desired|requirement|requirements|range|asking|minimum)\b|"
            r"\bto\s+consider\b|\blooking\s+for\b|\b(?:would|willing\s+to)\s+accept\b",
            n,
        )
    )
    if current == expected:
        return Ask("salary question: cannot tell current from expected", category="salary")
    asked = _currency_codes(label)
    if len(asked) > 1:
        return Ask("salary question names two currencies", category="salary")
    if current:
        if not s.current:
            return Ask("no current salary in data/facts.toml", category="salary")
        have = _currency_codes(s.current)
        if asked and have and asked != have:
            return Ask(f"asks in {next(iter(asked)).upper()}, your current salary is not",
                       category="salary")  # fmt: skip
        return Resolved(s.current, "facts:salary.current")
    home_cur, foreign_cur = s.home_currency.lower(), s.foreign_currency.lower()
    if asked:
        cur = next(iter(asked))
        key = "home" if cur == home_cur else "foreign" if cur == foreign_cur else None
    else:
        key = _jurisdiction(label, job, cfg)
    value = {"home": s.expected_home, "foreign": s.expected_foreign}.get(key or "", "")
    if not value:
        return Ask("no expected salary for this currency/country in data/facts.toml",
                   category="salary")  # fmt: skip
    return Resolved(value, f"facts:salary.expected_{key}")


def _legal(label: str, n: str, facts: Facts, job: dict, cfg: GateConfig) -> Outcome:
    if re.search(r"sponsor|\bvisas?\b|work\s+permit|require.*right\s+to\s+work", n):
        key = "sponsorship"
    elif re.search(r"authori[sz]|legally\s+(authori[sz]ed|entitled)|right\s+to\s+work", n) or (
        "work eligib" in n
    ):
        key = "authorized"
    else:
        return Ask("legal question with no standing answer", category="legal")
    where = _jurisdiction(label, job, cfg)
    if where is None:
        return Ask("work-authorization question for an unknown country", category="legal")
    value = getattr(getattr(facts.work_authorization, where), key)
    if not value:
        return Ask(f"no {where} {key} answer in data/facts.toml", category="legal")
    return Resolved(value, f"facts:work_authorization.{where}.{key}")


# --- skills and years (ported from jh/skills.py) ---------------------------
QUALIFIERS = {
    "cloud", "platform", "platforms", "technology", "technologies", "tool", "tools", "framework",
    "frameworks", "stack", "services", "service", "development", "programming", "language",
    "languages", "based", "solutions", "ecosystem", "hands", "on", "industry", "professional",
    "relevant", "total", "overall", "practical", "commercial", "production", "real", "world",
    "working", "work", "experience", "skills", "skill", "knowledge", "expertise", "using",
    "with", "in", "of", "the", "a", "an", "and", "as", "at", "least", "minimum", "years",
    "year", "yrs", "yr", "how", "many", "do", "you", "have", "your", "any", "if", "plus", "or",
    "more", "engineering", "hands-on", "is", "what",
}  # fmt: skip
_OVERALL = {
    "total", "overall", "how", "many", "years", "year", "yrs", "yr", "of", "relevant",
    "professional", "work", "working", "industry", "experience", "do", "you", "have",
    "your", "what", "is", "the", "number", "in", "current", "full", "time", "a",
}  # fmt: skip
_THRESHOLD = re.compile(
    r"\b(?:at\s+least\s+|minimum\s+(?:of\s+)?)?(\d+(?:\.\d+)?)\s*\+?\s*(?:or\s+more\s+)?"
    r"(?:yrs?|years?)\b(?:\s+of)?\s+(.+?)\s+(?:experience|exp)\b",
    re.I,
)
_THRESHOLD_AFTER = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*\+?\s*(?:or\s+more\s+)?(?:yrs?|years?)\b(?:\s+of)?(?:\s+\w+){0,2}?\s+"
    r"(?:experience|exp)\s+(?:in|with|on|using|working\s+with)\s+(.+?)\s*\??$",
    re.I,
)
_SUBJECT_AFTER = re.compile(
    r"(?:yrs?|years?)\s*(?:,?\s*if\s+any,?\s*)?(?:of\s+)?(?:\w+\s+){0,3}?(?:experience|exp)\b.*?"
    r"\b(?:in|with|on|using|as|working\s+(?:as|with|on))\s+(.+?)\s*\??$",
    re.I,
)


def _skill_words(subject: str) -> list[str]:
    s = re.sub(r"[^a-z0-9+#./\- ]+", " ", (subject or "").lower())
    return [t for t in re.split(r"[\s/,]+", s) if t and t not in QUALIFIERS]


def _osa_distance(a: str, b: str, limit: int) -> int:
    """Edit distance counting a swap of two neighbouring letters as one edit
    (optimal string alignment), with an early exit past `limit` (ported jh/naukri.py)."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev2: list[int] | None = None
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            swapped = i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]
            if prev2 is not None and swapped:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        if min(cur) > limit:
            return limit + 1
        prev2, prev = prev, cur
    return prev[-1]


def _real_terms() -> set[str]:
    from jobhunt.tailor.select import TECH_TERMS

    return {w for t in TECH_TERMS for w in re.split(r"[\s/]+", t.lower()) if w}


def typo_of(token: str, known: set[str]) -> str | None:
    """The known word that `token` misspells ('databrikcs' -> 'databricks'), or None.

    Narrow on purpose, because a wrong match puts your years against a skill you
    may not have: only words of 6+ letters; at most 1 edit (2 from 9 letters; a
    swapped pair counts as 1); the nearest known word must be unique; a word
    that is itself a real technology name is never a typo ('pyspark' is not a
    misspelt 'spark')."""
    t = (token or "").lower()
    if len(t) < 6 or not t.isalpha() or t in known or t in _real_terms():
        return None
    limit = 2 if len(t) >= 9 else 1
    hits = sorted((_osa_distance(t, k, limit), k) for k in known
                  if len(k) >= 6 and abs(len(k) - len(t)) <= limit)  # fmt: skip
    hits = [h for h in hits if h[0] <= limit]
    if not hits or (len(hits) > 1 and hits[0][0] == hits[1][0]):
        return None
    return hits[0][1]


def skill_known(subject: str, profile_text: str) -> bool:
    """Every fact-bearing word of the subject appears in your profile (a word
    misspelt by the form, like 'databrikcs', counts as the profile's word)."""
    words = _skill_words(subject)
    text = (profile_text or "").lower()
    vocab: set[str] | None = None
    for w in words:
        if re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", text):
            continue
        if vocab is None:
            vocab = set(re.findall(r"[a-z]{6,}", text))
        if typo_of(w, vocab) is None:
            return False
    return bool(words)


def years_for(subject: str, facts: Facts, profile_text: str) -> Outcome:
    words = _skill_words(subject)
    for k in (subject.strip().lower(), " ".join(words)):
        if v := facts.skills.years.get(k):
            return Resolved(v, f"facts:skills.years.{k}")
    if skill_known(subject, profile_text):
        if facts.work.years_experience:
            return Resolved(
                facts.work.years_experience, "facts:work.years_experience (skill on profile)"
            )
        return Ask("no total years in data/facts.toml", category="years")
    if facts.skills.unlisted_years and 1 <= len(words) <= 5:
        return Resolved(facts.skills.unlisted_years, "facts:skills.unlisted_years (not on profile)")
    return Ask(f"skill not on your profile: {' '.join(words) or subject}", category="years")


def _years(label: str, n: str, facts: Facts, profile_text: str) -> Outcome:
    q = re.sub(r"\s+", " ", label.replace("*", " ")).strip()
    yes_no = re.match(r"\s*(?:do|have|has|are)\b", q, re.I)
    m, after = _THRESHOLD.search(q), _THRESHOLD_AFTER.search(q)
    if yes_no and (m or after):
        if m and any(t not in QUALIFIERS for t in _skill_words(m.group(2))):
            need, subject = float(m.group(1)), m.group(2)
        elif after:
            need, subject = float(after.group(1)), after.group(2)
        else:
            need, subject = float((m or after).group(1)), ""
        got = (
            years_for(subject, facts, profile_text)
            if subject
            else Resolved(facts.work.years_experience, "facts:work.years_experience")
        )
        if isinstance(got, Resolved):
            try:
                return Resolved("Yes" if float(got.answer) >= need else "No", got.source,
                                f"{got.answer} vs {need:g}+")  # fmt: skip
            except ValueError:
                return Ask("years fact is not a number", category="years")
        return got
    if set(n.split()) <= _OVERALL:
        if facts.work.years_experience:
            return Resolved(facts.work.years_experience, "facts:work.years_experience")
        return Ask("no total years in data/facts.toml", category="years")
    sm = _SUBJECT_AFTER.search(q)
    if not sm:
        return None
    return years_for(sm.group(1), facts, profile_text)


def _notice(n: str, facts: Facts) -> Outcome:
    days = facts.work.notice_days.strip()
    if not days.isdigit():
        return Ask("no notice period in data/facts.toml", sensitive=False, category="notice")
    d = int(days)
    if m := re.search(r"join\w*\s+.*?(?:in|within)\s+(\d+)\s*(?:-|to)?\s*(\d+)?\s*days?", n):
        limit = int(m.group(2) or m.group(1))
        return Resolved("Yes" if d <= limit else "No", "facts:work.notice_days", f"{d} vs {limit}")
    if "notice" in n:
        return Resolved("Immediately" if d == 0 else f"{d} days", "facts:work.notice_days")
    return Resolved("Immediately" if d == 0 else f"Within {d} days", "facts:work.notice_days")


def _place_in(place: str, places: list[str]) -> bool:
    return any(re.search(rf"\b{re.escape(norm_label(p))}\b", place) for p in places if p.strip())


_CERT_STOP = {"do", "you", "have", "hold", "any", "a", "an", "the", "relevant", "valid",
              "active", "professional", "your", "are", "is", "there", "such", "as", "or",
              "and", "of", "in", "on"}  # fmt: skip


def _screeners(n: str, facts: Facts) -> Outcome:
    """Questions Naukri recruiters ask often, answered only when the SUBJECT was
    checked against your facts (the old repo's rule S4):
    * "Are you an ex-<X> employee? (if not, write NA)": X is none of your
      employers -> "NA" (or "No"); X is one -> asked (the true answer may need
      an employee id).
    * "Do you hold a <X> certification? If not, write NA": no certification of
      yours mentions X -> "NA"; one does, or no list in facts -> asked.
    * "Are you willing to relocate to <place>?": Yes / No from your
      relocate_yes / relocate_no lists; any other place -> asked.
    None: not one of these questions."""
    na = bool(re.search(r"(?:if\s+not|otherwise|else)\s+(?:please\s+)?(?:write|mention|put|"
                        r"type|enter)\s+na\b", n))  # fmt: skip
    if m := re.search(r"\bex\s?([a-z][a-z0-9&.]{1,30}?)\s+(?:employee|associate|staff)\b", n):
        mine = [x for x in (*facts.work.employers, facts.work.current_company) if x.strip()]
        if not mine:
            return Ask("no employers in data/facts.toml", sensitive=False, category="work")
        if any(m.group(1) in norm_label(x) for x in mine):
            return Ask(f"you worked at {m.group(1)}: the answer may need details",
                       sensitive=False, category="work")  # fmt: skip
        return Resolved("NA" if na else "No", "facts:work.employers", f"not {m.group(1)}")
    if na and re.search(r"\bcertifi(?:ed|cation|cations|cate|cates)\b", n):
        m = re.search(r"((?:[a-z0-9+#.]+\s+){0,4})certifi", n)
        subject = [t for t in (m.group(1).split() if m else [])
                   if t not in _CERT_STOP and len(t) > 1]  # fmt: skip
        mine = " ".join(norm_label(c) for c in facts.work.certifications)
        held = any(re.search(rf"\b{re.escape(t)}\b", mine) for t in subject)
        if not mine or not subject or held:
            return Ask("a certification question your facts cannot settle",
                       sensitive=False, category="work")  # fmt: skip
        return Resolved("NA", "facts:work.certifications", f"none mentions {' '.join(subject)}")
    # "Are you willing to relocate to Pune?", or the place first: "If not in
    # Bangalore, are you ready to relocate?" (Ashby, CUBE)
    m = re.search(r"\b(?:ready|willing|open|comfortable)\s+(?:to|with)\s+"
                  r"(?:relocat\w*|mov\w*)\s+(?:to\s+)?(.+)$", n)  # fmt: skip
    if not m and re.search(r"\b(?:ready|willing|open|comfortable)\s+(?:to|with)\s+relocat", n):
        m = re.search(r"\bif\s+(?:you\s+are\s+)?not\s+(?:based\s+|located\s+|currently\s+)?"
                      r"(?:in|at|from)\s+(.+?)\s+(?:are|would|will|do)\s+you\b", n)  # fmt: skip
    if m:
        place = m.group(1).strip()
        if _place_in(place, facts.work.relocate_yes):
            return Resolved("Yes", "facts:work.relocate_yes", place)
        if _place_in(place, facts.work.relocate_no):
            return Resolved("No", "facts:work.relocate_no", place)
        return Ask(f"relocation to {place}: not in your relocate lists",
                   sensitive=False, category="work")  # fmt: skip
    return None


# --------------------------------------------------------------------------
# the resolver
# --------------------------------------------------------------------------
def resolve(
    q: Question, facts: Facts, job: dict[str, Any], cfg: GateConfig, profile_text: str
) -> Outcome:
    label, n = q["label"], norm_label(q["label"])

    # Files and acknowledgements
    if q["kind"] == "file":
        # "Resume/CV", "Attach your resume", "Upload CV": the tailored résumé;
        # a cover letter never is, nor an "Autofill from resume" box (it only
        # pre-fills the form from the PDF; the real résumé field is elsewhere)
        if (
            "cover" not in n
            and not re.search(r"\bauto\s?-?fill", n)
            and (q["id"].startswith("resume") or re.search(r"\b(resume|cv|curriculum vitae)\b", n))
        ):
            return Resolved(RESUME, "your résumé (tailored in M5)")
        return None  # cover letter etc.: optional unless required
    if CONSENT_RE.search(n) or (re.search(r"\bconsent\b", n) and re.search(r"privacy|data", n)):
        return Resolved(CONSENT, "acknowledgement")

    # EEO / self-identification: from facts, or decline
    if q["section"] == "eeo" or EEO_RE.search(n):
        key = next((k for k in ("gender", "race", "veteran", "disability", "hispanic")
                    if re.search({"gender": r"gender|\bsex\b", "race": r"\brace\b|ethnic",
                                  "veteran": "veteran", "disability": "disab",
                                  "hispanic": r"hispanic|latino"}[k], n)), None)  # fmt: skip
        value = getattr(facts.eeo, key) if key else ""
        if facts.eeo.mode == "answer" and value:
            return Resolved(value, f"facts:eeo.{key}")
        if q.get("decline_option") or q["options"]:
            return Resolved(q.get("decline_option") or DECLINE, "facts:eeo.mode (decline)")
        return Ask("self-identification question with no answer in data/facts.toml",
                   category="eeo")  # fmt: skip

    # Legal: foreign-country questions other than authorization/sponsorship are
    # never answered from standing facts
    if LEGAL_RE.search(n):
        return _legal(label, n, facts, job, cfg)
    if PAY_RE.search(n):
        return _pay(label, n, facts, job, cfg)
    if REFERRAL_RE.search(n):
        src = SOURCE_REFERRAL.get((job.get("source") or job.get("ats") or "").lower(), "")
        return Resolved(src, "where the job was found") if src else None

    # Identity
    for pattern, key in IDENTITY_RULES:
        if re.search(pattern, n):
            value = getattr(facts.identity, key) or (
                facts.identity.city if key == "location" else ""
            )
            if key == "preferred_name" and not value:
                value = facts.identity.first_name
            if key == "full_name" and not value:
                value = f"{facts.identity.first_name} {facts.identity.last_name}".strip()
            return (
                Resolved(value, f"facts:identity.{key}")
                if value
                else Ask(f"no {key} in data/facts.toml", sensitive=False, category="identity")
            )

    # Your last working day ("LWD"), when you set last_working_days: a date
    # field keeps it relative (dated when filled); a text field gets the date
    # today, so a saved answer never carries a stale date into a later form
    if re.search(r"\blwd\b|last\s+working\s+day|last\s+day\s+(?:at|in|with)\s+", n):
        days = facts.work.last_working_days.strip()
        if days.isdigit():
            rel = f"in {int(days)} days, a weekday"
            if q["kind"] == "date":
                return Resolved(rel, "facts:work.last_working_days")
            when = to_date(rel, dt.date.today())
            return Resolved(when.strftime("%d %b %Y"), "facts:work.last_working_days")  # type: ignore[union-attr]

    # Current job
    if re.search(r"currently\s+(working|employed)|are\s+you\s+working", n):
        v = facts.work.currently_working
        return Resolved(v, "facts:work.currently_working") if v else None
    if re.search(r"(current|last|present)\s+(?:\w+\s+)?(company|employer)|payroll\s+company", n):
        v = facts.work.current_company
        return Resolved(v, "facts:work.current_company") if v else None
    if re.search(r"current\s+(?:job\s+)?(title|role|designation)|^designation", n):
        v = facts.work.current_title
        return Resolved(v, "facts:work.current_title") if v else None
    if re.search(r"(?:work|working)\s+(?:in|during)\s+(?:us|u s|est|pst)\s*(?:hours|time)", n):
        v = facts.work.us_hours
        return Resolved(v, "facts:work.us_hours") if v else None

    # Screeners seen on Naukri (ported jh/naukri.py, M7)
    if (out := _screeners(n, facts)) is not None:
        return out

    # Years and skills
    if re.search(r"\byears?\b|\byrs?\b", n) and "experience" in n:
        return _years(label, n, facts, profile_text)
    total = (
        r"(?:what\s+is\s+your\s+)?(?:total|overall)\s+(?:it\s+|work\s+|professional\s+)?"
        r"experience(?:\s+(?:in|with|on|as)\s+(.+))?$"
    )
    if m := re.match(total, n):
        # "Total IT Experience?" (no "years" in it): your total, or one skill's years
        if m.group(1):
            return years_for(m.group(1), facts, profile_text)
        if facts.work.years_experience:
            return Resolved(facts.work.years_experience, "facts:work.years_experience")
        return Ask("no total years in data/facts.toml", category="years")
    have = (
        r"(?:do|have)\s+you\s+(?:have\s+)?(?:any\s+)?(?:hands on\s+)?"
        r"(?:experience|worked)\s+(?:in|with|on|as)\s+(?:an?\s+)?(.+)$"
    )
    if m := re.match(have, n):
        return (
            Resolved("Yes", "skill on your profile")
            if skill_known(m.group(1), profile_text)
            else None
        )

    # A date field asking when you are available, kept relative ("in 7 days")
    # and turned into a date when the form is filled: a start or joining date is
    # today + notice_days; any other availability ("Date Available", interview
    # availability) is today + available_days when you set it
    if q["kind"] == "date":
        start = re.search(r"start|join|commenc|notice|when\s+can\s+you", n)
        if not start and not re.search(r"avail|interview|earliest", n):
            return None  # date of birth, graduation...: not an availability
        key = "notice_days"
        if not start and facts.work.available_days.strip():
            key = "available_days"
        days = getattr(facts.work, key).strip()
        if not days.isdigit():
            return Ask("no notice period in data/facts.toml", sensitive=False, category="notice")
        d = int(days)
        return Resolved("today" if d == 0 else f"in {d} days", f"facts:work.{key}")

    # Notice period / start date
    if re.search(r"notice\s*period|start\s*date|when\s+can\s+you\s+(start|join)|"
                 r"how\s+soon|join\w*\s+.*?(in|within)\s+\d+", n):  # fmt: skip
        return _notice(n, facts)
    return None


# --------------------------------------------------------------------------
# options (ported match_label: strict, never substring)
# --------------------------------------------------------------------------
DECLINE_WORDS = ("decline", "prefer not", "don't wish", "do not wish", "not to say",
                 "not to identify", "no answer")  # fmt: skip
_CONSENT_WORDS = re.compile(
    r"\bagree|\bconsent|\backnowledg|\bconfirm|\baccept|\bi have read|\bunderstood\b"
)
# Real forms glue units to numbers: "0-3yrs", "13yrs+", "15 Days - 30 days", "90days+".
_NUM = r"(\d+(?:\.\d+)?)"
_UNIT = r"\s*(?:years?|yrs?|days?|months?|weeks?|lpa|lakhs?|lacs?)?"
_RANGE = re.compile(rf"^\s*{_NUM}{_UNIT}\s*(?:-|–|to)\s*{_NUM}(?![\d.])")
_OPEN_UP = re.compile(
    rf"^\s*(?:(?:more|greater)\s+than\s+{_NUM}|{_NUM}{_UNIT}\s*(?:\+|or\s+more|and\s+above|plus))"
)
_OPEN_DOWN = re.compile(rf"^\s*(?:less\s+than|under|below|fewer\s+than)\s+{_NUM}")
_LAKH = 100_000
_IN_LAKHS = re.compile(r"\blpa\b|\blakhs?\b|\blacs?\b")
_FOREIGN_MONEY = re.compile(r"\b(?:usd|eur|gbp|cad|aud|sgd|aed|chf|jpy)\b|[$€£]")
# The same city under two names is compared as one ("Bangalore" is "Bengaluru").
CITY_ALIASES = {"bangalore": "bengaluru", "gurgaon": "gurugram", "bombay": "mumbai",
                "madras": "chennai", "calcutta": "kolkata", "trivandrum": "thiruvananthapuram",
                "cochin": "kochi", "mysore": "mysuru"}  # fmt: skip
_CITY_RE = re.compile(r"\b(" + "|".join(CITY_ALIASES) + r")\b")
_OTHER = re.compile(
    r"^(?:any\s+)?others?(?:\s+(?:city|cities|location|locations|country|countries|state|"
    r"states|place|places))?(?:\s+please\s+specify|\s+specify)?$"
)
OPTION_ALIASES: dict[str, set[str]] = {
    "india": {"91", "india 91", "91 india", "in", "ind"},
    "united states": {"us", "usa", "united states of america"},
}


def _city(n: str) -> str:
    """A normalised label with each city under one name."""
    return _CITY_RE.sub(lambda m: CITY_ALIASES[m.group(1)], n)


def _lakhs(text: str) -> float | None:
    """An Indian salary in lakhs, for options in LPA: "18 LPA" -> 18,
    "1800000" or "INR 18,00,000" -> 18. Another currency: None (asked)."""
    if _FOREIGN_MONEY.search(text):
        return None
    m = re.search(_NUM, text.replace(",", ""))
    if not m:
        return None
    x = float(m.group(1))
    if _IN_LAKHS.search(text) or x < 1_000:  # already in lakhs ("18", "18 LPA")
        return x
    # LEARN: a lakh is 100,000 rupees; LPA = lakhs per annum. A figure of a
    # lakh or more is rupees; between 1,000 and a lakh it is neither: asked.
    return x / _LAKH if x >= _LAKH else None


def other_option(options: list[str], want: str) -> str | None:
    """The form's own "Other" option for a plain fact no option names, or None.

    Only for a definite text value: never a number (ranges decide those), never
    yes/no, and only when no option shares its first word (a near-miss such as
    "Kochi (Infopark)" is asked, not "Other").
    """
    w = _city(norm_label(want))
    if not w or w in ("yes", "no") or want in (DECLINE, CONSENT) or re.search(r"\d", w):
        return None
    first = w.split()[0]
    named = [o for o in options if not _OTHER.match(norm_label(o))]
    if any(first in _city(norm_label(o)).split() for o in named):
        return None
    others = [o for o in options if _OTHER.match(norm_label(o))]
    return others[0] if len(others) == 1 else None


def _range_option(options: list[str], want: str) -> str | None:
    """A number picks the one option whose range holds it: 5 -> "4-6 Years".

    A number on a boundary two ranges share ("3-5yrs" / "5-7yrs") is decided by
    what it measures. Days you must WAIT (notice, "Within 30 days") take the
    range that ENDS there: 30 -> "15-30 days", since you can join within it.
    Years you HAVE take the range that STARTS there: 5 -> "5-7yrs", since you
    have at least that. Any other overlap is ambiguous: asked.
    """
    text = str(want).lower()
    if any(_IN_LAKHS.search((o or "").lower()) for o in options):
        x = _lakhs(text)
        if x is None:
            return None
    else:
        m = re.match(rf"^\s*(?:within\s+)?{_NUM}", text)
        if not m:
            return None
        x = float(m.group(1))
    hits: list[tuple[str, float, float]] = []  # (option, low, high)
    for o in options:
        s = (o or "").lower()
        if (r := _RANGE.match(s)) and float(r.group(1)) <= x <= float(r.group(2)):
            hits.append((o, float(r.group(1)), float(r.group(2))))
        elif r := _OPEN_UP.match(s):
            lo = float(r.group(1) or r.group(2))
            if (x > lo) if r.group(1) else (x >= lo):
                hits.append((o, lo, float("inf")))
        elif (r := _OPEN_DOWN.match(s)) and x < float(r.group(1)):
            hits.append((o, float("-inf"), float(r.group(1))))
    # Open bounds that all point one way ("more than 8 LPA", "more than 15 LPA",
    # "More than 26 LPA") are all true: the tightest one is the answer.
    if len(hits) > 1 and all(h[2] == float("inf") for h in hits):
        return max(hits, key=lambda h: h[1])[0]
    if len(hits) > 1 and all(h[1] == float("-inf") for h in hits):
        return min(hits, key=lambda h: h[2])[0]
    if len(hits) == 2:
        edge = 2 if re.search(r"\bdays?\b", text) else 1  # wait: range ends at x
        hits = [h for h in hits if h[edge] == x]
    return hits[0][0] if len(hits) == 1 else None


def match_option(options: list[str], want: str) -> str | None:
    """The option that means `want`, or None (ask). Exact after normalising;
    else a whole-word prefix on either side, unique only; else a declared alias;
    else a number inside a range option. Never a substring: "No" must not match
    "Yes - I will need sponsorship now"."""
    w = _city(norm_label(want))
    if want == DECLINE or not w:
        hits = [o for o in options if any(d in (o or "").lower() for d in DECLINE_WORDS)]
        return hits[0] if len(hits) == 1 else None
    if want == CONSENT:
        hits = [
            o for o in options
            if (_CONSENT_WORDS.search(norm_label(o)) or norm_label(o) == "yes")
            and not re.search(r"disagree|\bnot\b|\bdon t\b|\bdecline", norm_label(o))
        ]  # fmt: skip
        return hits[0] if len(hits) == 1 else None
    for o in options:
        if _city(norm_label(o)) == w:
            return o
    # Fixed in the port: the prefix rule below let "5" pick "5-10 years" when
    # "0-5 years" also holds 5. A number is matched by the range logic only.
    numeric = bool(re.fullmatch(r"\d+(?:\.\d+)?", w))
    hits = (
        []
        if numeric
        else [
            o
            for o in options
            if (n := _city(norm_label(o))) and (n.startswith(w + " ") or w.startswith(n + " "))
        ]
    )
    if len(hits) == 1:
        return hits[0]
    if not hits:
        group = {w} | next(
            (ali | {k} for k, ali in OPTION_ALIASES.items() if w == k or w in ali), set()
        )
        alias = [o for o in options if norm_label(o) in group]
        if len(alias) == 1:
            return alias[0]
    if m := re.search(r"(\d+)\s*days?", w):  # "within 30 days" -> "30 days"
        same = [o for o in options if re.search(rf"(?<!\d){m.group(1)}(?!\d)", norm_label(o))]
        if len(same) == 1:
            return same[0]
    if w in ("immediately", "immediate"):
        same = [o for o in options if "immediate" in norm_label(o)]
        if len(same) == 1:
            return same[0]
    return _range_option(options, want)
