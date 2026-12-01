"""What the console's pages draw, computed from store rows (ADR-044).

The stores return counts and rows (core/applications.py `overview`,
`not_applied`); this module turns them into what a page shows: which bucket
an application is in, the donut's segments, the funnel's bars, the steps of
one application. No SQL and no HTML here.

LEARN: a small "view model" between the data and the template keeps Jinja to
loops and prints, and keeps the arithmetic (percentages, log-scaled bars)
testable on plain dicts. The charts are SVG drawn from these numbers on the
server, so the page needs no chart library and no inline style (the console's
Content-Security-Policy forbids both, see web/app.py).
"""

from __future__ import annotations

import datetime as dt
import math
from typing import Any

# Outcomes that mean the application reached the company.
SENT = frozenset({"submitted", "applied_by_you"})

# bucket -> (label, tone). The tone is a CSS class (console.css: .tone-*).
BUCKETS: dict[str, tuple[str, str]] = {
    "sent": ("Sent", "ok"),
    "waiting": ("Waiting for you", "warn"),
    "running": ("In progress", "info"),
    "dry_run": ("Approved in a dry run", "violet"),
    "declined": ("Declined by you", "dim"),
    "other": ("Ended, not sent", "bad"),
}
NOT_STARTED: dict[str, tuple[str, str]] = {
    "qualified": ("Not applied: qualified", "cyan"),
    "needs_me": ("Not applied: yours to decide", "amber"),
}
# Mail stages past "it arrived" (tracker/rules.py STAGE), best first.
REPLY_STAGES = ("offer", "interview", "assessment", "rejection")
# tones for a job's stage (from its mail), a mail's category and a triage verdict
STAGE_TONES = {"applied": "cyan", "confirmation": "ok", "assessment": "violet",
               "interview": "warn", "offer": "pink", "rejection": "bad"}  # fmt: skip
MAIL_TONES = {**STAGE_TONES, "recruiter": "info", "other": "dim"}
VERDICTS = {"qualified": ("qualified", "cyan"), "needs_me": ("yours to decide", "amber")}


def bucket(stage: str | None, outcome: str | None) -> str:
    """Where one application stands, in the dashboard's words."""
    if stage == "waiting":
        return "waiting"
    if stage == "running":
        return "running"
    if outcome in SENT:
        return "sent"
    if outcome == "approved_dry_run":
        return "dry_run"
    if outcome and (outcome.startswith("rejected") or outcome == "skipped_by_you"):
        return "declined"
    return "other"


def bucket_counts(outcomes: list[dict[str, Any]]) -> dict[str, int]:
    counts = dict.fromkeys(BUCKETS, 0)
    for r in outcomes:
        counts[bucket(r["stage"], r["outcome"])] += r["n"]
    return counts


def donut(parts: list[tuple[str, str, int]]) -> list[dict[str, Any]]:
    """Segments for an SVG ring whose circumference is 100 (r = 15.9155):
    each part's stroke-dasharray is its percentage, its offset where the one
    before it ended (25 = start at twelve o'clock)."""
    total = sum(n for _, _, n in parts)
    out, done = [], 0.0
    for label, tone, n in parts:
        pct = 100.0 * n / total if total else 0.0
        if n:
            dash = max(pct - 0.8, 0.4)  # a hairline gap between segments
            out.append({"label": label, "tone": tone, "n": n, "pct": round(pct, 1),
                        "dash": f"{dash:.2f} {100 - dash:.2f}",
                        "offset": f"{25 - done:.2f}"})  # fmt: skip
        else:
            out.append({"label": label, "tone": tone, "n": 0, "pct": 0.0, "dash": None,
                        "offset": None})  # fmt: skip
        done += pct
    return out


def log_width(n: int, top: int) -> float:
    """A bar's width in % on a log scale: 20,000 postings and 6 sent on one axis."""
    if n <= 0 or top <= 0:
        return 0.0
    return round(max(100.0 * math.log10(n + 1) / math.log10(top + 1), 2.0), 1)


def overview(data: dict[str, Any], caps: Any) -> dict[str, Any]:
    """The dashboard: tiles, the applied-vs-not ring, the funnel, today's caps."""
    b = bucket_counts(data["outcomes"])
    open_q = data["not_started"].get("qualified", 0)
    open_n = data["not_started"].get("needs_me", 0)
    verdicts, progress = data["verdicts"], data["progress"]
    replies = sum(progress.get(s, 0) for s in REPLY_STAGES)
    talks = sum(progress.get(s, 0) for s in ("offer", "interview", "assessment"))
    applications = sum(b.values())
    ring = donut([(label, tone, b[k]) for k, (label, tone) in BUCKETS.items()]
                 + [(label, tone, data["not_started"].get(k, 0))
                    for k, (label, tone) in NOT_STARTED.items()])  # fmt: skip
    steps = [
        ("Postings found", data["postings"]),
        ("Kept by triage", verdicts.get("qualified", 0) + verdicts.get("needs_me", 0)),
        ("Jobs started", applications),
        ("Sent", b["sent"]),
        ("Replies", replies),
    ]
    top = max((n for _, n in steps), default=0)
    funnel = []
    for i, (label, n) in enumerate(steps):
        prev = steps[i - 1][1] if i else None
        rate = f"{100 * n / prev:.1f}%" if prev else None
        funnel.append({"label": label, "n": n, "w": log_width(n, top), "rate": rate})
    today = data["today"]
    meters = [
        {"label": "Company portals", "n": today.get("portal", 0), "cap": caps.portal_per_day},
        {"label": "Naukri", "n": today.get("naukri", 0), "cap": caps.naukri_per_day},
    ]
    for m in meters:
        m["w"] = round(100 * min(m["n"], m["cap"]) / m["cap"], 1) if m["cap"] else 0.0
    return {
        "buckets": b,
        "applications": applications,
        "not_applied": open_q + open_n,
        "open_qualified": open_q,
        "open_needs_me": open_n,
        "replies": replies,
        "talks": talks,
        "progress": progress,
        "ring": ring,
        "ring_total": sum(s["n"] for s in ring),
        "funnel": funnel,
        "meters": meters,
    }


STEPS = (("review", "Review"), ("questions", "Questions"), ("approve", "Approval"),
         ("sent", "Sent"))  # fmt: skip


def steps(app: dict[str, Any], kind: str | None) -> list[dict[str, str]]:
    """The stepper on an application's page: done / current / todo / stopped.

    A job triage qualified skips review, and a form without questions skips
    questions; the stepper still shows them (done), so every page has the same
    four steps. A hand-off takes the approval's place."""
    where = {"review": 0, "questions": 1, "approve": 2, "handoff": 2, "check_sent": 3}
    b = bucket(app.get("stage"), app.get("outcome"))
    out = []
    for i, (key, label) in enumerate(STEPS):
        if key == "approve" and kind == "handoff":
            label = "Hand-off"
        if kind in where:
            state = "done" if i < where[kind] else ("current" if i == where[kind] else "todo")
        elif b == "sent":
            state = "done"
        elif b in ("dry_run", "declined", "other"):
            state = "done" if i < 3 else "stopped"
            if i == 3:
                label = "Dry run: not sent" if b == "dry_run" else "Not sent"
        else:  # running, or a thread that has not paused yet
            state = "todo"
        out.append({"key": key, "label": label, "state": state})
    return out


def when(iso: str | None) -> str:
    """'2026-12-01T07:07:48Z' -> 'Dec 1, 07:07' (UTC; the page adds 'ago' in your time)."""
    if not iso:
        return ""
    try:
        t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return iso[:16].replace("T", " ")
    return f"{t:%b} {t.day}, {t:%H:%M}"
