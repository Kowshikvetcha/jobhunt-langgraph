"""The tracker's rules: which mail is about an application, and which application.

Plain functions, no LangGraph, no LLM (ADR-037):

    screen(meta, companies, cfg)         ignore it, or read it further (and why)
    company_keys(stated, sender)          the company a mail is from, as words to match
    match(mail, candidates)               the application it is about, or why none
    STAGE                                 the stage a category sets for the job

LEARN: the same split as triage (chapter 05): rules first (free, exact, most
mail never reaches a model), the LLM only for what rules cannot read (is this
a rejection or an interview invite?), and code for the decision that changes
data (which job it is about). A model's "company" is a fact to match, never
the match itself.
"""

from __future__ import annotations

import re
from email.utils import parseaddr
from typing import Any

from jobhunt.core.attempts import normalize_company, normalize_title
from jobhunt.core.settings import TrackerSettings

# The stage a category moves the job to (recruiter / other: no stage).
STAGE = {"confirmation": "confirmation", "assessment": "assessment",
         "interview": "interview", "offer": "offer", "rejection": "rejection"}  # fmt: skip

# Words in a subject or snippet that suggest an application's mail.
JOB_WORDS = re.compile(
    r"\b(application|applied|apply|candidacy|candidate|interview|assessment|assignment|"
    r"coding (test|challenge)|offer|position|role|opening|opportunity|recruit\w*|hiring|"
    r"shortlist\w*|screening|next steps?)\b", re.I
)  # fmt: skip

# Mail services and ATS senders say nothing about WHICH company: their domain is no key.
FREEMAIL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "yahoo.com",
            "yahoo.co.in", "live.com", "icloud.com", "proton.me", "protonmail.com"}  # fmt: skip
# Words in a sender's name that are not the company: "Acme Talent Team" -> "Acme".
SENDER_NOISE = {"talent", "acquisition", "team", "recruiting", "recruitment", "recruiter",
                "careers", "career", "jobs", "hiring", "hr", "people", "no", "reply",
                "noreply", "notifications", "notification", "via", "greenhouse", "lever",
                "workday", "ashby", "workable", "smartrecruiters", "icims", "the", "at",
                "from", "and", "of", "mail", "do", "not"}  # fmt: skip
# Company words too common to identify a company on their own.
GENERIC = {"data", "tech", "technology", "technologies", "solutions", "services", "global",
           "india", "systems", "software", "digital", "labs", "group", "consulting", "ai",
           "analytics", "cloud", "it", "info", "infotech", "international", "networks",
           "partners", "ventures", "holdings", "the", "and", "of"}  # fmt: skip


def parse_sender(sender: str) -> tuple[str, str, str]:
    """'Acme Talent <jobs@acme.example.com>' -> ('Acme Talent', address, 'acme.example.com')."""
    name, addr = parseaddr(sender or "")
    domain = addr.rsplit("@", 1)[-1].lower() if "@" in addr else ""
    return name.strip().strip('"'), addr.lower(), domain


def domain_in(domain: str, domains: list[str]) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in domains)


def screen(meta: dict[str, Any], companies: list[str],
           cfg: TrackerSettings) -> tuple[bool, str]:  # fmt: skip
    """(read further?, why). Decided from the sender, subject and snippet only:
    an ignored mail's body is never downloaded (ADR-038)."""
    subject, snippet = meta.get("subject", ""), meta.get("snippet", "")
    for pat in cfg.ignore_subjects:
        if re.search(pat, subject, re.I):
            return False, f"subject: {pat}"
    name, _addr, domain = parse_sender(meta.get("sender", ""))
    if domain_in(domain, cfg.ats_domains):
        return True, f"sender: {domain}"
    text = f"{name} {subject} {snippet}"
    for c in companies:
        if names_company(text, c):
            return True, f"names {c}"
    if JOB_WORDS.search(f"{subject} {snippet}"):
        return True, "job words"
    return False, "not about an application"


def _distinct(words: list[str]) -> list[str]:
    return [w for w in words if w not in GENERIC and len(w) >= 3]


def names_company(text: str, company: str) -> bool:
    """`text` names `company`: all of its distinctive words, as whole words."""
    words = normalize_company(company).split()
    key = _distinct(words)
    if not key:
        return False
    hay = " " + " ".join(re.findall(r"[a-z0-9]+", (text or "").lower())) + " "
    return all(f" {w} " in hay for w in key)


def company_keys(stated: str, sender: str, skip_domains: list[str] | tuple = ()) -> list[str]:
    """Names this mail could be from, most trusted first: what the mail itself
    says; else the sender's name without its noise words, and the sender's
    domain unless it is a mailbox service or an ATS (which say nothing about
    WHICH company)."""
    if stated.strip():
        return [stated.strip()]
    keys = []
    name, _addr, domain = parse_sender(sender)
    rest = [w for w in re.findall(r"[A-Za-z0-9&]+", name) if w.lower() not in SENDER_NOISE]
    if rest:
        keys.append(" ".join(rest))
    if domain and domain not in FREEMAIL and not domain_in(domain, list(skip_domains)):
        parts = domain.split(".")
        if len(parts) >= 2:
            keys.append(parts[-2] if parts[-2] not in ("co", "com") else parts[0])
    return list(dict.fromkeys(keys))


def same_company(a: str, b: str) -> bool:
    """Equal after normalising, or one's distinctive words all inside the other's
    ("Acme" ~ "Acme Analytics Pvt Ltd"; "Data Corp" is no "Data Labs")."""
    wa, wb = normalize_company(a).split(), normalize_company(b).split()
    if not wa or not wb:
        return False
    if wa == wb:  # "Data Corp" and "Data Labs" are both "data": not enough on its own
        return bool(_distinct(wa))
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    key = _distinct(short)
    return bool(key) and set(key) <= set(long_)


def title_score(a: str, b: str) -> float:
    """Word overlap of two job titles (Jaccard), 0..1."""
    ta, tb = set(normalize_title(a).split()), set(normalize_title(b).split())
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def match(mail: dict[str, Any], candidates: list[dict[str, Any]],
          skip_domains: list[str] | tuple = ()) -> tuple[dict | None, str]:  # fmt: skip
    """(the application this mail is about, how) or (None, why not).

    A company the mail itself names is the only key (a mail from "Gamma Corp"
    is never matched through its sender's domain). Only applications started
    before the mail arrived; sent ones (a confirmed attempt) first. One
    company -> that one; several at one company -> the clearly best title;
    anything less certain is left for you."""
    received = mail["received_at"]
    keys = company_keys(mail.get("company") or "", mail.get("sender") or "", skip_domains)
    if not keys:
        return None, "the mail names no company"
    earlier = [c for c in candidates if (c.get("created_at") or "") <= received]
    for pool in ([c for c in earlier if c.get("sent")], earlier):
        hits = [c for c in pool if any(same_company(k, c["company"]) for k in keys)]
        if len(hits) == 1:
            return hits[0], "company"
        if len(hits) > 1:
            role = mail.get("role") or mail.get("subject") or ""
            scored = sorted(((title_score(role, c["title"]), c) for c in hits),
                            key=lambda x: -x[0])  # fmt: skip
            best, second = scored[0][0], scored[1][0]
            if best >= 0.5 and best > second:
                return scored[0][1], "company+title"
            jobs = ", ".join(c["job_id"] for c in hits[:4])
            return None, f"{len(hits)} applications at this company ({jobs}): link it yourself"
    return None, f"no application to {keys[0]!r}"
