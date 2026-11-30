"""Nodes and routing of the tailor subgraph (wiring: graph.py).

    load_master --> rewrite --> check --(passes)----------------> compose --> render
         |            ^           |                                 ^
         |            +-(problems, rounds left)                     |
         |                        +-(problems, no rounds left: revert them)
         +-(no LLM: tailor.llm off, no JD, no master) --------------+

LEARN: this is the EVALUATOR-OPTIMIZER workflow (docs/learn/11-workflow-patterns.md):
one LLM writes (`rewrite`, role "smart"), an evaluator grades (`check`: rules
in code first, then role "judge"), and a conditional edge sends the findings
back to the writer until the draft passes or the round budget is spent. The
loop is bounded by a counter in state, not by hope — and what still fails at
the end is reverted to your own wording rather than shipped (`compose`).
"""

from __future__ import annotations

import asyncio
import difflib
import hashlib
from collections import Counter
from typing import Any, Literal

from langchain_core.exceptions import OutputParserException
from langgraph.runtime import Runtime
from pydantic import ValidationError

from jobhunt.answers.facts import load_facts
from jobhunt.core.budget import BudgetExceeded
from jobhunt.core.context import AppContext, get_services
from jobhunt.tailor import checks
from jobhunt.tailor.prompts import Draft, FactCheck, check_messages, rewrite_messages
from jobhunt.tailor.render import md_to_html, page_html, render_pdf
from jobhunt.tailor.resume import (
    EXPERIENCE_TITLES,
    SUMMARY_TITLES,
    MasterMissing,
    find_section,
    load_master_text,
    masker_for,
    master_view,
    parse_md,
    relpath,
    render_md,
    safe_name,
    source_texts,
)
from jobhunt.tailor.select import (
    TECH_TERMS,
    coverage,
    load_projects,
    project_bullet,
    select_projects,
    stack_line,
    top_keywords,
)
from jobhunt.tailor.state import TailorState
from jobhunt.triage.prompts import trim_jd


async def _jd(services: Any, job_id: str) -> str:
    rows = await asyncio.to_thread(services.triage.jobs_with_text, [job_id])
    return rows[0]["jd"] if rows else ""


# --------------------------------------------------------------------------
# load_master: your résumé, the job's keywords, the rule-based choices
# --------------------------------------------------------------------------
async def load_master(state: TailorState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    settings = services.settings
    try:
        md = await asyncio.to_thread(load_master_text, settings)
    except MasterMissing as exc:
        return {"tailored": {"status": "missing", "reason": str(exc)}}
    masker = await asyncio.to_thread(masker_for, settings)
    try:
        master = master_view(md, masker)
    except ValueError as exc:  # not in the expected shape: say so, don't fail the thread
        return {"tailored": {"status": "invalid", "reason": str(exc)}}
    jd = await _jd(services, state["job_id"])
    keywords = top_keywords(
        jd, [*master["skills"], *settings.triage.gates.weights], settings.tailor.keywords
    )
    catalogue = await asyncio.to_thread(load_projects, settings.paths.projects)
    fallback = ""
    if not settings.tailor.llm:
        fallback = "LLM tailoring is off (tailor.llm = false)"
    elif not jd.strip():
        fallback = "no job description is stored for this job"
    return {
        "master": master,
        "keywords": keywords,
        "vocabulary": sorted({*TECH_TERMS, *keywords, *(s.lower() for s in master["skills"])}),
        "projects": select_projects(jd, catalogue),
        "stack_line": stack_line(jd, master["skills"]),
        "coverage_before": coverage(master["text"], keywords),
        "fallback": fallback,
        "round": 0,
        # Fixed for this run: a settings change later cannot stretch the loop.
        "max_rounds": settings.tailor.max_rounds,
    }


def route_after_load(state: TailorState) -> Literal["rewrite", "compose", "__end__"]:
    if "tailored" in state:  # no master résumé: nothing to tailor
        return "__end__"
    return "compose" if state["fallback"] else "rewrite"


# --------------------------------------------------------------------------
# rewrite: the OPTIMIZER (role "smart")
# --------------------------------------------------------------------------
def _draft_from(out: Draft) -> dict[str, Any]:
    """The model's draft with ids the checks and the judge can refer to."""
    return {
        "summary": {"id": "summary", "text": out.summary.strip(),
                    "sources": list(dict.fromkeys(out.summary_sources))},
        "roles": [
            {"role_id": r.role_id.strip(),
             "bullets": [{"id": f"{r.role_id.strip()}.d{i}", "text": b.text.strip(),
                          "sources": list(dict.fromkeys(s.strip() for s in b.sources))}
                         for i, b in enumerate(r.bullets, 1)]}
            for r in out.roles
        ],
        "notes": out.notes.strip(),
    }  # fmt: skip


async def rewrite(state: TailorState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    cfg = services.settings.tailor
    done = state.get("round", 0)
    revising = done > 0 and state.get("draft") is not None
    jd = trim_jd(await _jd(services, state["job_id"]), services.settings.triage.llm.max_jd_chars)
    messages = rewrite_messages(
        master=state["master"], job=state["job"], jd=jd, keywords=state["keywords"],
        min_bullets=cfg.min_bullets_per_role, max_words=cfg.max_bullet_words,
        previous=state.get("draft") if revising else None,
        problems=state.get("problems") if revising else None,
    )  # fmt: skip
    try:
        async with services.budget.atrack("smart"):
            model = (await services.models.achat("smart")).with_structured_output(Draft)
            out: Draft = await model.ainvoke(messages)
    except BudgetExceeded:
        return {"stopped": "the daily LLM budget was reached", "round": done + 1}
    except (OutputParserException, ValidationError) as exc:
        return {"stopped": f"the model's draft could not be read ({type(exc).__name__})",
                "round": done + 1}  # fmt: skip
    return {"draft": _draft_from(out), "round": done + 1}


def route_after_rewrite(state: TailorState) -> Literal["check", "compose"]:
    return "compose" if state.get("stopped") else "check"


# --------------------------------------------------------------------------
# check: the EVALUATOR (rules in code, then role "judge")
# --------------------------------------------------------------------------
async def check(state: TailorState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    cfg = services.settings.tailor
    draft, master = state["draft"], state["master"]
    assert draft is not None  # route_after_rewrite only comes here with a new draft
    problems = checks.check_draft(
        draft, master, vocabulary=state["vocabulary"],
        min_bullets=cfg.min_bullets_per_role, max_words=cfg.max_bullet_words,
    )  # fmt: skip
    by, stopped = "rules", ""
    if not problems:
        # LEARN: rules first, judge second. The judge is the expensive evaluator,
        # so it only sees drafts that already pass every check code can do.
        by = "judge"
        items = checks.draft_items(draft)
        try:
            async with services.budget.atrack("judge"):
                judge = (await services.models.achat("judge")).with_structured_output(FactCheck)
                verdict: FactCheck = await judge.ainvoke(
                    check_messages(items, source_texts(master))
                )
            given = {v.id.strip(): v for v in verdict.verdicts}
            for item in items:
                v = given.get(item["id"])
                if v is None:  # fail closed: an item the judge skipped is not checked
                    problems.append(checks.problem(item["id"], "judge", "no verdict returned"))
                elif not v.supported:
                    problems.append(checks.problem(item["id"], "judge", v.problem or "unsupported"))
        except BudgetExceeded:
            stopped = "the daily LLM budget was reached before the judge could check the draft"
        except (OutputParserException, ValidationError) as exc:
            stopped = f"the judge's verdict could not be read ({type(exc).__name__})"
        if stopped:  # unchecked: every item counts as failing (and is reverted)
            problems = [checks.problem(i["id"], "unchecked", stopped) for i in items]
    entry = {"round": state["round"], "by": by, "problems": len(problems),
             "kinds": dict(Counter(p["kind"] for p in problems))}  # fmt: skip
    out: dict[str, Any] = {"problems": problems, "checks": [entry]}
    if stopped:
        out["stopped"] = stopped
    return out


def route_after_check(state: TailorState) -> Literal["rewrite", "compose"]:
    if state.get("stopped") or not state["problems"]:
        return "compose"
    # LEARN: the loop guard. A counter in state bounds the cycle; LangGraph's
    # recursion_limit is only the last line of defence (chapter 01).
    return "rewrite" if state["round"] < state["max_rounds"] else "compose"


# --------------------------------------------------------------------------
# compose: the content that goes on the résumé (pure: no I/O)
# --------------------------------------------------------------------------
async def compose(state: TailorState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    master, keywords = state["master"], state["keywords"]
    draft = state.get("draft")
    if draft is None:
        final = checks.baseline_final(master, keywords)
        final.update(status="baseline", reverted=[],
                     reason=state.get("fallback") or state.get("stopped") or "")  # fmt: skip
        return {"final": final}
    final, reverted = checks.repair(
        draft, master, state.get("problems", []), keywords=keywords,
        min_bullets=services.settings.tailor.min_bullets_per_role,
    )  # fmt: skip
    final.update(
        status="tailored_with_reverts" if reverted else "tailored",
        reverted=reverted,
        reason=state.get("stopped", "") or (
            f"{len(reverted)} item(s) failed the last check and use your wording"
            if reverted else ""),
        notes=draft.get("notes", ""),
    )  # fmt: skip
    return {"final": final}


# --------------------------------------------------------------------------
# render: the files (a side effect, so it is its own node, safe to repeat)
# --------------------------------------------------------------------------
def _tailored_doc(md: str, final: dict[str, Any], unmask: Any, state: TailorState) -> dict:
    doc = parse_md(md)
    summary = find_section(doc, SUMMARY_TITLES)
    if summary is not None:
        line = state.get("stack_line")
        summary["intro"] = ([line, ""] if line else []) + [unmask(final["summary"]["text"])]
    exp = find_section(doc, EXPERIENCE_TITLES)
    assert exp is not None  # master_view refused a résumé without one
    for sub, role in zip(exp["subs"], final["roles"], strict=True):
        sub["bullets"] = [unmask(b["text"]) for b in role["bullets"]]
    if state.get("projects"):
        bullets = [project_bullet(p) for p in state["projects"]]
        existing = find_section(doc, ("projects",))
        if existing is not None:
            existing.update(intro=[], bullets=bullets, subs=[])
        else:
            doc["sections"].append({"title": "Projects", "intro": [], "bullets": bullets,
                                    "subs": []})  # fmt: skip
    return doc


def _changes(final: dict[str, Any], master: dict[str, Any], unmask: Any) -> dict[str, Any]:
    """What the approval shows: every bullet with the master lines it came from."""
    src = {k: unmask(v) for k, v in source_texts(master).items()}
    roles = []
    for mrole, role in zip(master["roles"], final["roles"], strict=True):
        cited = {sid for b in role["bullets"] for sid in b["sources"]}
        roles.append({
            "role": unmask(mrole["heading"]),
            "bullets": [{"text": unmask(b["text"]), "status": b["status"],
                         "from": [src.get(s, s) for s in b["sources"]]}
                        for b in role["bullets"]],
            "dropped": [unmask(b["text"]) for b in mrole["bullets"] if b["id"] not in cited],
        })  # fmt: skip
    return {
        "summary": {"before": src["s1"], "after": unmask(final["summary"]["text"]),
                    "status": final["summary"]["status"]},
        "roles": roles,
    }  # fmt: skip


def file_stem(first: str, last: str, job: dict[str, Any]) -> str:
    """'First_Last_Company': the name a recruiter sees on the uploaded file.

    Board-derived company names are often a lowercase slug ("capco"): those
    are capitalised; a name with its own capitals ("YipitData") is kept.
    """
    name = "_".join(p for p in (safe_name(first, ""), safe_name(last, "")) if p) or "Resume"
    company = (job.get("company") or "").strip()
    if company and company == company.lower():
        company = company.title()
    return f"{name}_{safe_name(company, 'Company')}"


async def render(state: TailorState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    settings = services.settings
    md = await asyncio.to_thread(load_master_text, settings)
    masker = await asyncio.to_thread(masker_for, settings)
    current = master_view(md, masker)  # same order as load_master: same placeholders
    master, final = state["master"], state["final"]
    if current["sha"] != master["sha"]:
        # The file was edited mid-run: the draft cites lines that may no longer
        # exist. Use the current file as it is (reordered), never the stale draft.
        master = current
        final = {**checks.baseline_final(current, state["keywords"]), "status": "baseline",
                 "reverted": [], "reason": "data/resume_source.md changed while tailoring; "
                 "your current résumé is used, reordered"}  # fmt: skip
    tailored_md = render_md(_tailored_doc(md, final, masker.unmask, state))
    md_sha = hashlib.sha256(tailored_md.encode("utf-8")).hexdigest()

    # LEARN: content-addressed output. The folder is named by the résumé's own
    # hash, so running this node again (a retry, a resumed crash) rewrites the
    # same files instead of piling up copies.
    facts = await asyncio.to_thread(load_facts, settings.paths.facts)
    stem = file_stem(facts.identity.first_name, facts.identity.last_name, state["job"])
    folder = settings.paths.artifacts / "resumes" / safe_name(state["job_id"]) / md_sha[:10]
    md_path, html_path, diff_path = (folder / f"{stem}{ext}" for ext in (".md", ".html", ".diff"))
    diff = "".join(difflib.unified_diff(
        md.splitlines(keepends=True), tailored_md.splitlines(keepends=True),
        fromfile="resume_source.md", tofile=md_path.name, n=1,
    ))  # fmt: skip

    def write_text() -> None:
        folder.mkdir(parents=True, exist_ok=True)
        md_path.write_text(tailored_md, encoding="utf-8")
        html_path.write_text(page_html(md_to_html(tailored_md)), encoding="utf-8")
        diff_path.write_text(diff, encoding="utf-8")

    await asyncio.to_thread(write_text)
    pdf_path, pdf_info, pdf_error = folder / f"{stem}.pdf", {}, ""
    if settings.tailor.pdf:
        try:
            channel = settings.tailor.browser_channel
            pdf_info = await render_pdf(tailored_md, pdf_path, channel=channel)
        except Exception as exc:  # no browser, or an event loop without subprocesses
            first_line = (str(exc).splitlines() or [""])[0][:200]
            pdf_error = f"{type(exc).__name__}: {first_line}"
    made = pdf_path if pdf_info else md_path
    data = await asyncio.to_thread(made.read_bytes)
    root = settings.paths.root
    before = state["coverage_before"]
    body = render_md({"header": [], "sections": parse_md(tailored_md)["sections"]})
    after = coverage(body, state["keywords"])
    tailored = {
        "status": final["status"],
        "reason": final.get("reason", ""),
        "rounds": state.get("round", 0),
        "checks": state.get("checks", []),
        "file": relpath(made, root),
        "sha256": hashlib.sha256(data).hexdigest(),
        "pdf": bool(pdf_info),
        "pages": pdf_info.get("pages"),
        "pdf_error": pdf_error,
        "md": relpath(md_path, root),
        "diff": relpath(diff_path, root),
        "coverage": {"before": f"{before['matched']}/{before['total']}",
                     "after": f"{after['matched']}/{after['total']}",
                     "missing": after["missing"][:10]},
        "stack_line": state.get("stack_line"),
        "projects": [p["title"] for p in state.get("projects", [])],
        "notes": final.get("notes", ""),
        "changes": _changes(final, master, masker.unmask),
        "master_sha": master["sha"],
    }  # fmt: skip
    return {"tailored": tailored}
