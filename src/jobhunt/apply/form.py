"""From approved answers to a fill plan, and from a fill report to what you approve.

Pure functions (no browser, no I/O), so the rules are easy to test:
* only answers with status "ok" are filled; "skip" items stay blank;
* the résumé field gets the TAILORED file, nothing else does;
* phone and the city field get their own handling (a country picker, geocoded
  suggestions);
* self-identification the form does not require is "voluntary": if it cannot
  be filled it is a warning, never a reason to stop.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from jobhunt.answers.resolvers import RESUME
from jobhunt.apply.channels.greenhouse import FieldPlan

KINDS = {"text", "textarea", "select", "multiselect", "date"}
# "Autofill from resume", "Auto-fill with your CV": a box that reads the PDF to
# pre-fill the form (Ashby, Lever). It is not the application's résumé field.
AUTOFILL_RE = re.compile(r"\bauto[\s-]?fill", re.I)
PLAIN_RESUME_RE = re.compile(r"^\W*(resume|résumé|cv|resume\s*/\s*cv|cv\s*/\s*resume)\W*$", re.I)


def resume_target(answers: dict[str, Any]) -> str | None:
    """The ONE file field that gets the tailored résumé.

    Greenhouse: the field named "resume". Other forms (read from the page): the
    best file field answered with the résumé: never an autofill box, a required
    field before an optional one, a field labelled just "Resume"/"CV" before
    others, then page order. (It used to be the first one: on an Ashby form
    that was the optional "Autofill from resume" box, so the required Resume
    field stayed empty and the submit was refused.)"""
    items = [i for i in answers.get("items", [])
             if i["status"] == "ok" and i["kind"] == "file" and i["answer"] == RESUME]  # fmt: skip
    if not answers.get("from_page"):
        return "resume" if any(i["id"] == "resume" for i in items) else None
    items = [i for i in items if not AUTOFILL_RE.search(i["label"] or "")]
    if not items:
        return None

    def rank(n: int) -> tuple[bool, bool, int]:
        return (not items[n]["required"], not PLAIN_RESUME_RE.match(items[n]["label"] or ""), n)

    return items[min(range(len(items)), key=rank)]["id"]


def form_plan(answers: dict[str, Any], resume_file: Path | None) -> list[FieldPlan]:
    plan: list[FieldPlan] = []
    target = resume_target(answers)
    for item in answers.get("items", []):
        if item["status"] != "ok":
            continue
        value, kind = item["answer"], item["kind"]
        if kind == "file":
            # Only ONE upload, the tailored résumé, into resume_target's field;
            # cover letters, autofill boxes and other uploads stay empty.
            if value != RESUME or resume_file is None or item["id"] != target:
                continue
            value = str(resume_file)
        elif item["id"] == "phone":
            kind = "phone"
        elif kind == "location" or item["id"] == "location":
            kind = "location"
        elif kind not in KINDS:
            kind = "text"
        plan.append(FieldPlan(
            id=item["id"], label=item["label"], kind=kind, value=value,
            required=bool(item["required"]),
            voluntary=item.get("section") == "eeo" and not item["required"],
            source=item.get("source", ""),
        ))  # fmt: skip
    return plan


def calling_code(phone: str, phone_e164: str) -> str:
    """'+91' from facts '9876543210' / '+919876543210'; '' when it can't be told."""
    national = re.sub(r"\D", "", phone).lstrip("0")
    full = re.sub(r"\D", "", phone_e164)
    if national and full.endswith(national) and len(full) > len(national):
        return full[: len(full) - len(national)]
    return ""


def packet_form(form: dict[str, Any]) -> dict[str, Any]:
    """What the approval shows of the filled form (and what its hash covers):
    every field with what was wanted and what the page held when read back."""
    keys = ("status", "reason", "url", "read_by", "screenshot")
    out = {k: form.get(k) for k in keys if form.get(k)}
    if "fields" in form:
        out["fields"] = [
            {"label": f["label"], "wanted": f["wanted"], "got": f["got"], "ok": f["ok"]}
            for f in form["fields"]
        ]
        out["problems"] = form.get("problems", [])
        out["warnings"] = form.get("warnings", [])
    return out
