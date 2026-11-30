"""Checking a draft, and repairing what fails.

The EVALUATOR half of the loop has two layers, cheapest first (ADR-024):

1. `check_draft` — rules in code, free and certain. Because every bullet cites
   the master bullets it states, code can verify that it
     * keeps every role, with a sensible number of bullets,
     * cites real bullets of ITS OWN role (no borrowing between employers),
     * uses no number its sources lack,
     * names no tool/technology its sources lack (a job keyword that is not a
       known tech term must at least appear somewhere in your résumé),
     * uses only the private placeholders its sources have,
     * stays within the word limit.
2. The judge LLM (nodes.check) — only when the rules find nothing — for what
   code cannot see: inflated ownership, widened scope, merged claims.

`repair` runs when the loop ends with problems left: every failing item goes
back to YOUR wording (the master bullets it cited), so nothing unchecked ever
reaches the résumé. Fail closed, like the rest of the project.
"""

from __future__ import annotations

import re
from typing import Any

from jobhunt.core.pii import PLACEHOLDER_RE
from jobhunt.tailor.resume import source_texts
from jobhunt.tailor.select import TECH_TERMS, baseline_order, has_term

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
SUMMARY_WORD_FACTOR = 2  # the summary may be twice as long as one bullet


def _norm_number(n: str) -> str:
    n = n.replace(",", "")  # "1,000" == "1000"
    if "." in n:
        n = n.rstrip("0").rstrip(".")  # "4.0" == "4"
    return n or "0"


def _numbers(text: str) -> set[str]:
    return {_norm_number(n) for n in NUMBER_RE.findall(PLACEHOLDER_RE.sub(" ", text))}


def _placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER_RE.findall(text))


def _words(text: str) -> int:
    return len(re.findall(r"\S+", text))


def problem(item: str, kind: str, message: str) -> dict[str, str]:
    return {"item": item, "kind": kind, "message": message}


def _content_checks(
    item: str,
    text: str,
    sources_text: str,
    *,
    master_text: str,
    vocabulary: list[str],
    max_words: int,
) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    if not text.strip():
        return [problem(item, "empty", "is empty")]
    extra = sorted(_numbers(text) - _numbers(sources_text))
    if extra:
        found.append(problem(item, "number", f"states {', '.join(extra)}; its sources do not"))
    tech = {t.lower() for t in TECH_TERMS}
    for term in vocabulary:
        if not has_term(text, term) or has_term(sources_text, term):
            continue
        # A known tech term must be in the cited sources; another job keyword
        # ("scalable", "airbyte") must at least appear somewhere in your résumé.
        if term in tech or not has_term(master_text, term):
            found.append(problem(item, "term", f"adds '{term}', which its sources do not state"))
    if leaked := sorted(_placeholders(text) - _placeholders(sources_text)):
        found.append(problem(item, "private", f"uses {', '.join(leaked)} from elsewhere"))
    if _words(text) > max_words:
        found.append(problem(item, "length", f"has {_words(text)} words (limit {max_words})"))
    return found


def check_draft(
    draft: dict[str, Any],
    master: dict[str, Any],
    *,
    vocabulary: list[str],
    min_bullets: int,
    max_words: int,
) -> list[dict[str, str]]:
    """Every rule violation in the draft, as {"item", "kind", "message"}. [] = passes."""
    sources = source_texts(master)
    found: list[dict[str, str]] = []

    # --- summary: may draw on anything in the résumé ---
    s = draft["summary"]
    unknown = [sid for sid in s["sources"] if sid not in sources]
    if unknown:
        found.append(problem("summary", "citation", f"cites unknown ids {unknown}"))
    cited = " ".join(sources[sid] for sid in ["s1", *s["sources"]] if sid in sources)
    # Terms: the summary may use anything your résumé states, not only what it cites.
    found += _content_checks(
        "summary", s["text"], f"{cited} {master['text']}", master_text=master["text"],
        vocabulary=vocabulary, max_words=max_words * SUMMARY_WORD_FACTOR,
    )  # fmt: skip
    # ...but its numbers must come from what it cites (or the master summary).
    found = [p for p in found if not (p["item"] == "summary" and p["kind"] == "number")]
    if extra := sorted(_numbers(s["text"]) - _numbers(cited)):
        found.append(problem("summary", "number", f"states {', '.join(extra)}, not in its sources"))

    # --- roles ---
    master_roles = {r["id"]: r for r in master["roles"]}
    seen: set[str] = set()
    for role in draft["roles"]:
        rid = role["role_id"]
        if rid not in master_roles:
            found.append(problem(rid, "structure", "is not a role of the master résumé"))
            continue
        if rid in seen:
            found.append(problem(rid, "structure", "appears twice"))
            continue
        seen.add(rid)
        own = {b["id"]: b["text"] for b in master_roles[rid]["bullets"]}
        need = min(min_bullets, len(own))
        if len(role["bullets"]) < need:
            found.append(problem(rid, "structure", f"has {len(role['bullets'])} bullets; "
                                                   f"keep at least {need}"))  # fmt: skip
        if len(role["bullets"]) > len(own):
            found.append(problem(rid, "structure", f"has {len(role['bullets'])} bullets; "
                                                   f"the master has {len(own)}"))  # fmt: skip
        for b in role["bullets"]:
            if not b["sources"]:
                found.append(problem(b["id"], "citation", "cites no master bullet"))
                continue
            foreign = [sid for sid in b["sources"] if sid not in own]
            if foreign:
                found.append(problem(b["id"], "citation",
                                     f"cites {foreign}, not bullets of role {rid}"))  # fmt: skip
            cited = " ".join(own[sid] for sid in b["sources"] if sid in own)
            heading = master_roles[rid]["heading"]
            found += _content_checks(
                b["id"], b["text"], f"{heading} {cited}", master_text=master["text"],
                vocabulary=vocabulary, max_words=max_words,
            )  # fmt: skip
    for rid in master_roles:
        if rid not in seen and not any(p["item"] == rid for p in found):
            found.append(problem(rid, "structure", "is missing from the draft"))
    return found


def draft_items(draft: dict[str, Any]) -> list[dict[str, Any]]:
    """The summary and every bullet, as items for the judge."""
    items = [{"id": "summary", "text": draft["summary"]["text"],
              "sources": ["s1", *draft["summary"]["sources"]]}]  # fmt: skip
    for role in draft["roles"]:
        items += [{"id": b["id"], "text": b["text"], "sources": b["sources"]}
                  for b in role["bullets"]]  # fmt: skip
    return items


# --------------------------------------------------------------------------
# The final résumé content: a checked draft, a repaired draft, or the baseline
# --------------------------------------------------------------------------
def _bullet_status(text: str, sources: list[str], own: dict[str, str]) -> str:
    return "kept" if len(sources) == 1 and own.get(sources[0], "").strip() == text.strip() \
        else "rewritten"  # fmt: skip


def baseline_final(master: dict[str, Any], keywords: list[str]) -> dict[str, Any]:
    """Your own summary and bullets, reordered by keyword hits (no LLM)."""
    return {
        "summary": {"text": master["summary"]["text"], "sources": ["s1"], "status": "kept"},
        "roles": [
            {"role_id": r["id"],
             "bullets": [{"text": b["text"], "sources": [b["id"]], "status": "kept"}
                         for b in baseline_order(r["bullets"], keywords)]}
            for r in master["roles"]
        ],
    }  # fmt: skip


def repair(
    draft: dict[str, Any],
    master: dict[str, Any],
    problems: list[dict[str, str]],
    *,
    keywords: list[str],
    min_bullets: int,
) -> tuple[dict[str, Any], list[str]]:
    """The draft with every failing item put back in your wording.

    Returns (final content, ids of the items that were reverted).
    """
    failing = {p["item"] for p in problems}
    reverted: list[str] = []
    if "summary" in failing:
        summary = {"text": master["summary"]["text"], "sources": ["s1"], "status": "reverted"}
        reverted.append("summary")
    else:
        summary = {"text": draft["summary"]["text"], "sources": draft["summary"]["sources"],
                   "status": "rewritten"}  # fmt: skip

    drafted = {r["role_id"]: r for r in draft["roles"]}
    roles = []
    for mrole in master["roles"]:
        rid = mrole["id"]
        own = {b["id"]: b["text"] for b in mrole["bullets"]}
        ordered = baseline_order(mrole["bullets"], keywords)
        if rid in failing or rid not in drafted:
            # The role as a whole is wrong: your bullets, keyword order.
            bullets = [{"text": b["text"], "sources": [b["id"]], "status": "reverted"}
                       for b in ordered]  # fmt: skip
            reverted.append(rid)
            roles.append({"role_id": rid, "bullets": bullets})
            continue
        passing = [b for b in drafted[rid]["bullets"] if b["id"] not in failing]
        used = {sid for b in passing for sid in b["sources"]}
        bullets = []
        for b in drafted[rid]["bullets"]:
            if b["id"] not in failing:
                status = _bullet_status(b["text"], b["sources"], own)
                bullets.append({"text": b["text"], "sources": b["sources"], "status": status})
                continue
            reverted.append(b["id"])
            for sid in b["sources"]:  # its cited bullets, verbatim, if not used elsewhere
                if sid in own and sid not in used:
                    used.add(sid)
                    bullets.append({"text": own[sid], "sources": [sid], "status": "reverted"})
        for b in ordered:  # top up to the minimum with your best remaining bullets
            if len(bullets) >= min(min_bullets, len(own)):
                break
            if b["id"] not in used:
                used.add(b["id"])
                bullets.append({"text": b["text"], "sources": [b["id"]], "status": "reverted"})
        roles.append({"role_id": rid, "bullets": bullets})
    return {"summary": summary, "roles": roles}, reverted
