"""Your master résumé (data/resume_source.md) as data the tailor can work on.

The file is plain Markdown in a fixed shape (template: samples/resume.example.md):

    # Name                      <- header: name and contact lines, never sent to an LLM
    contact line
    ## Professional Summary     <- one paragraph            -> id "s1"
    ## Work Experience
    ### Title — Employer (dates) <- one role per heading     -> ids "r1", "r2", ...
    - bullet                     <- one fact-bearing line    -> ids "r1.b1", "r1.b2", ...
    ## Technical Skills          <- "- **Group:** a, b, c"   (never rewritten)
    ## Education / ...           <- copied as they are

`master_view` gives every summary and bullet a stable id and MASKS private
values with numbered placeholders (core/pii.Masker): the LLM cites ids, code
checks the citations, and the real values return only when the file is
written (tailor/render.py). Parsing and rendering are ported from the old
pipeline's jh/tailor.py (parse_md / render_md).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from jobhunt.core.pii import Masker, literal_patterns, load_private_values
from jobhunt.core.settings import AppSettings

SUMMARY_TITLES = ("professional summary", "summary", "profile")
EXPERIENCE_TITLES = ("work experience", "experience", "professional experience")


class MasterMissing(FileNotFoundError):
    pass


# --------------------------------------------------------------------------
# Markdown <-> sections (ported)
# --------------------------------------------------------------------------
def parse_md(md: str) -> dict[str, Any]:
    """Split into header + sections; experience sections keep their role headings."""
    header: list[str] = []
    sections: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    sub: dict[str, Any] | None = None
    for line in re.sub(r"<!--.*?-->", "", md, flags=re.S).splitlines():
        if line.startswith("## "):
            current = {"title": line[3:].strip(), "intro": [], "bullets": [], "subs": []}
            sections.append(current)
            sub = None
        elif line.startswith("### ") and current is not None:
            sub = {"title": line[4:].strip(), "intro": [], "bullets": []}
            current["subs"].append(sub)
        elif line.startswith("- "):
            target = sub or current
            if target is not None:
                target["bullets"].append(line[2:].strip())
        else:
            target = sub or current
            if target is None:
                header.append(line)
            elif line.strip():
                target["intro"].append(line.strip())
    while header and not header[-1].strip():
        header.pop()
    while header and not header[0].strip():  # left by a removed <!-- comment -->
        header.pop(0)
    return {"header": header, "sections": sections}


def render_md(doc: dict[str, Any]) -> str:
    out = list(doc["header"])
    for sec in doc["sections"]:
        out += ["", f"## {sec['title']}", ""]
        out += sec["intro"]
        out += [f"- {b}" for b in sec["bullets"]]
        for sub in sec["subs"]:
            out += ["", f"### {sub['title']}", ""]
            out += sub["intro"]
            out += [f"- {b}" for b in sub["bullets"]]
    return "\n".join(out).strip() + "\n"


def find_section(doc: dict[str, Any], titles: tuple[str, ...]) -> dict[str, Any] | None:
    for sec in doc["sections"]:
        if sec["title"].strip().lower().startswith(titles):
            return sec
    return None


def resume_skills(doc: dict[str, Any]) -> list[str]:
    """Skill terms exactly as the résumé lists them ("- **Group:** a, b, c" bullets)."""
    out: list[str] = []
    for sec in doc["sections"]:
        if "skill" in sec["title"].lower():
            for b in sec["bullets"]:
                body = re.sub(r"^\*\*[^*]+\*\*\s*", "", b)
                out += [t.strip().rstrip(".") for t in body.split(",") if t.strip()]
    unique: dict[str, str] = {}
    for t in out:
        unique.setdefault(t.lower(), t)
    return list(unique.values())


# --------------------------------------------------------------------------
# The master view: ids + masking
# --------------------------------------------------------------------------
def load_master_text(settings: AppSettings) -> str:
    path = settings.paths.resume_source
    if not path.exists():
        raise MasterMissing(
            f"{path} not found: put your master résumé there "
            "(template: samples/resume.example.md, or `jobhunt init`)"
        )
    return path.read_text(encoding="utf-8")


def masker_for(settings: AppSettings) -> Masker:
    return Masker(literal_patterns(load_private_values(settings.paths.private_values)))


def master_view(md: str, masker: Masker) -> dict[str, Any]:
    """The masked, id-tagged view of the master résumé that goes into graph state.

    Masking order is fixed (summary, then each role heading and its bullets), so
    the same file always gives the same placeholders: render rebuilds the
    Masker from the file to put the values back.
    """
    doc = parse_md(md)
    summary_sec = find_section(doc, SUMMARY_TITLES)
    exp = find_section(doc, EXPERIENCE_TITLES)
    if exp is None or not exp["subs"]:
        raise ValueError(
            "the master résumé needs a '## Work Experience' section with '### role' headings"
        )
    summary = masker.mask(" ".join(summary_sec["intro"])) if summary_sec else ""
    roles = []
    for i, sub in enumerate(exp["subs"], 1):
        roles.append({
            "id": f"r{i}",
            "heading": masker.mask(sub["title"]),
            "bullets": [{"id": f"r{i}.b{j}", "text": masker.mask(b)}
                        for j, b in enumerate(sub["bullets"], 1)],
        })  # fmt: skip
    skills = resume_skills(doc)
    # The text an LLM may draw facts from (header excluded), for term checks.
    body = render_md({"header": [], "sections": doc["sections"]})
    return {
        "sha": hashlib.sha256(md.encode("utf-8")).hexdigest()[:16],
        "summary": {"id": "s1", "text": summary},
        "roles": roles,
        "skills": skills,
        "text": masker.mask(body),
    }


def source_texts(master: dict[str, Any]) -> dict[str, str]:
    """id -> masked text for every citable item ("s1", "r1.b1", ...; "skills")."""
    out = {"s1": master["summary"]["text"], "skills": ", ".join(master["skills"])}
    for role in master["roles"]:
        for b in role["bullets"]:
            out[b["id"]] = b["text"]
    return out


def safe_name(text: str, fallback: str = "x") -> str:
    """Filename-safe on Windows: letters/digits, everything else one underscore."""
    return re.sub(r"[^A-Za-z0-9]+", "_", text or "").strip("_") or fallback


def relpath(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()
