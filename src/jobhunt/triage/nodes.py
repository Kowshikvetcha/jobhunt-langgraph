"""Nodes and routing of the triage graph (wiring: graph.py).

    select_jobs --(route_jd)--> fetch_jd x N --> apply_rules --(route_fit)--> assess_fit x M
         |                                            ^                              |
         +---------------- (no JD to fetch) ----------+                            review
                                                   finish <--(route_judge)-- judge x K

* select_jobs  title gate for every candidate (cheap), queue JD downloads
* fetch_jd     one list-only posting's description (SmartRecruiters, Breezy)
* apply_rules  location / work-mode / years / keyword gates -> skip, needs_me or pass
* assess_fit   LLM (role "fast"): structured fit assessment of one job   [cached]
* review       code: assessment -> score -> qualified / skipped / borderline
* judge        LLM (role "judge"): second opinion on one borderline job  [cached]
* finish       store the judged verdicts, summary
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
import uuid
from typing import Any, Literal

from langgraph.errors import NodeError
from langgraph.runtime import Runtime
from langgraph.types import Command, Send

from jobhunt.core.budget import BudgetExceeded
from jobhunt.core.context import AppContext, get_http, get_services
from jobhunt.discover.sources import JD_FETCHERS, BoardNotFound
from jobhunt.triage.profile import load_fit_profile
from jobhunt.triage.prompts import (
    PROMPT_VERSION,
    FitAssessment,
    JudgeVerdict,
    fit_messages,
    jd_hash,
    judge_messages,
    trim_jd,
)
from jobhunt.triage.rules import GateConfig, gate, gather_evidence, title_gate
from jobhunt.triage.state import FitTask, JDTask, JudgeTask, TriageState
from jobhunt.triage.verdict import fit_score, llm_outcome


def new_run_id() -> str:
    return "t" + time.strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]


def triage_version(settings_version: str, llm_on: bool, profile_hash: str) -> str:
    """Stamp stored with each verdict: [triage] settings + prompt version + profile."""
    parts = [settings_version, PROMPT_VERSION if llm_on else "rules-only", profile_hash]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]


def _row(state: TriageState, job_id: str, verdict: str, code: str, **extra: Any) -> dict:
    return {
        "job_id": job_id,
        "run_id": state["run_id"],
        "rules_version": state["rules_version"],
        "stage": "rules",
        "verdict": verdict,
        "reason_code": code,
        **extra,
    }


# --------------------------------------------------------------------------
# select_jobs: who needs triage, and the title gate (no JD needed)
# --------------------------------------------------------------------------
async def select_jobs(state: TriageState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    settings = services.settings
    cfg = GateConfig.from_settings(settings.triage)
    llm_on = state.get("llm", True) and settings.triage.llm.enabled
    profile_hash = ""
    if llm_on:  # fail early, before any work, if there is no profile to assess against
        profile_hash = (await asyncio.to_thread(load_fit_profile, settings)).hash
    # A verdict is current only if made with the same settings, prompt and
    # profile. Change any of them and every job is triaged again; the LLM
    # cache answers whatever did not actually change.
    version = triage_version(cfg.version, llm_on, profile_hash)

    run_id = new_run_id()
    candidates = await asyncio.to_thread(
        services.triage.candidates,
        version,
        limit=state.get("limit", 0),
        job_ids=state.get("job_ids"),
        retriage=state.get("retriage", False),
    )
    base = {"run_id": run_id, "rules_version": version}
    skipped, passed = [], []
    for job in candidates:
        if result := title_gate(job["title"], cfg):
            skipped.append(_row(base, job["id"], "skipped", result.code, reasons=result.reasons))
        else:
            passed.append(job)

    missing = await asyncio.to_thread(services.triage.ids_without_text, [j["id"] for j in passed])
    need_jd: list[JDTask] = [
        {
            "job_id": j["id"],
            "ats": j["ats"],
            "token": j["board_token"],
            "ats_job_id": j["ats_job_id"],
        }
        for j in passed
        if j["id"] in missing and j["ats"] in JD_FETCHERS and j["board_token"] and j["ats_job_id"]
    ]
    await asyncio.to_thread(services.triage.start_run, run_id)
    await asyncio.to_thread(services.triage.save, skipped)
    spent = await asyncio.to_thread(services.budget.spent_today)
    return {
        **base,
        "llm": llm_on,
        "profile_hash": profile_hash,
        "spent_at_start": spent,
        "title_passed": [j["id"] for j in passed],
        "need_jd": need_jd,
        "counts": {"considered": len(candidates), "skipped": len(skipped)},
    }


def route_jd(state: TriageState) -> list[Send] | Literal["apply_rules"]:
    if not state.get("need_jd"):
        return "apply_rules"
    return [Send("fetch_jd", task) for task in state["need_jd"]]


# --------------------------------------------------------------------------
# fetch_jd: one posting's description (the list endpoint had none)
# --------------------------------------------------------------------------
async def fetch_jd(task: JDTask, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    http = await get_http(runtime)
    try:
        text = await JD_FETCHERS[task["ats"]](http, task["token"], task["ats_job_id"])
    except BoardNotFound:
        text = ""  # the posting is gone; apply_rules records "no_jd"
    if text:
        await asyncio.to_thread(services.triage.set_job_text, task["job_id"], text)
    return {"jd_fetched": [{"job_id": task["job_id"], "ok": bool(text)}]}


async def fetch_jd_failed(task: JDTask, error: NodeError) -> Command:
    # Same pattern as discover: one failure is one record, and the run goes on.
    return Command(
        update={"jd_fetched": [{"job_id": task["job_id"], "ok": False, "error": str(error.error)}]},
        goto="apply_rules",
    )


# --------------------------------------------------------------------------
# apply_rules: the remaining deterministic gates, in one batch
# --------------------------------------------------------------------------
def _evaluate_batch(state: TriageState, services: Any) -> tuple[list[dict], list[FitTask], dict]:
    cfg = GateConfig.from_settings(services.settings.triage)
    fit_model = services.models.config("fast").model
    rows: list[dict] = []
    tasks: list[FitTask] = []
    counts: dict[str, int] = {}
    for job in services.triage.jobs_with_text(state.get("title_passed", [])):
        if not job["jd"]:
            rows.append(_row(state, job["id"], "needs_me", "no_jd", reasons=["no job text found"]))
            counts["needs_me"] = counts.get("needs_me", 0) + 1
            continue
        ev = gather_evidence(job, cfg)
        result = gate(job, ev, cfg)
        evidence = {
            "reasons": result.reasons,
            "work_mode": ev.work_mode,
            "work_evidence": ev.work_evidence,
            "years_min": ev.years_min,
            "years_max": ev.years_max,
            "year_evidence": ev.year_evidence,
            "stack_score": ev.stack_score,
            "stack_terms": ev.stack_terms,
        }
        if result.verdict == "skip":
            rows.append(_row(state, job["id"], "skipped", result.code, **evidence))
            counts["skipped"] = counts.get("skipped", 0) + 1
        elif result.verdict == "needs_me":
            rows.append(_row(state, job["id"], "needs_me", result.code, **evidence))
            counts["needs_me"] = counts.get("needs_me", 0) + 1
        elif not state.get("llm"):
            rows.append(_row(state, job["id"], "qualified", "rules_pass", **evidence))
            counts["qualified"] = counts.get("qualified", 0) + 1
        else:
            # Passed every rule: recorded as pending until the LLM has looked at it,
            # so a crash or an exhausted budget leaves a visible, resumable state.
            rows.append(_row(state, job["id"], "pending", "awaiting_llm", **evidence))
            tasks.append(
                FitTask(
                    job_id=job["id"],
                    title=job["title"],
                    company=job["company"],
                    location=job["location"],
                    jd_hash=jd_hash(job["jd"]),
                    profile_hash=state.get("profile_hash", ""),
                    model=fit_model,
                )
            )
    services.triage.save(rows)
    return rows, tasks, counts


async def apply_rules(state: TriageState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    # Regexes over ~1,500 descriptions: CPU work, kept off the event loop.
    _rows, tasks, counts = await asyncio.to_thread(_evaluate_batch, state, services)
    return {"fit_tasks": tasks, "counts": {**counts, "llm_candidates": len(tasks)}}


def route_fit(state: TriageState) -> list[Send] | Literal["finish"]:
    if not state.get("fit_tasks"):
        return "finish"
    return [Send("assess_fit", task) for task in state["fit_tasks"]]


# --------------------------------------------------------------------------
# assess_fit: ONE job, LLM role "fast" — pure, so it can be cached
# --------------------------------------------------------------------------
def fit_cache_key(task: FitTask) -> str:
    """LEARN: CachePolicy(key_func=...) gets the node's input (here, the Send
    payload). Everything that changes the answer is in the key; nothing else."""
    # .get(): `graph.get_graph()` (diagrams, Studio) dry-runs the graph and calls
    # this with placeholder input that has none of these keys.
    fields = {k: task.get(k) for k in FitTask.__annotations__}
    raw = json.dumps({"v": PROMPT_VERSION, **fields}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


async def _job_and_profile(services: Any, job_id: str) -> tuple[dict, str]:
    profile = await asyncio.to_thread(load_fit_profile, services.settings)
    [job] = await asyncio.to_thread(services.triage.jobs_with_text, [job_id])
    return job, profile.text


async def assess_fit(task: FitTask, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    job, profile = await _job_and_profile(services, task["job_id"])
    jd = trim_jd(job["jd"], services.settings.triage.llm.max_jd_chars)
    # LEARN: BudgetExceeded is RAISED here, not returned as data (compare M0).
    # A returned result would be cached and replayed tomorrow; an exception is
    # never cached, so tomorrow's run asks the model again.
    async with services.budget.atrack("fast"):
        model = (await services.models.achat("fast")).with_structured_output(FitAssessment)
        assessment: FitAssessment = await model.ainvoke(fit_messages(profile, job, jd))
    return {"assessments": [{"job_id": task["job_id"], "fit": assessment.model_dump()}]}


async def assess_failed(task: FitTask, error: NodeError) -> Command:
    exc = error.error
    record = {
        "job_id": task["job_id"],
        "error": f"{type(exc).__name__}: {exc}"[:300],
        "budget": isinstance(exc, BudgetExceeded),
    }
    return Command(update={"assessments": [record]}, goto="review")


# --------------------------------------------------------------------------
# review: assessment -> score -> verdict (code, not a model)
# --------------------------------------------------------------------------
async def review(state: TriageState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    llm = services.settings.triage.llm
    tasks = {t["job_id"]: t for t in state.get("fit_tasks", [])}
    judge_model = services.models.config("judge").model
    updates: list[dict] = []
    borderline: list[JudgeTask] = []
    counts: dict[str, int] = {}

    def count(key: str) -> None:
        counts[key] = counts.get(key, 0) + 1

    for a in state.get("assessments", []):
        task = tasks[a["job_id"]]
        models = {"fit": task["model"]}
        if a.get("error"):
            code = "budget_exhausted" if a.get("budget") else "llm_error"
            updates.append(
                {"job_id": a["job_id"], "stage": "rules", "verdict": "pending", "reason_code": code}
            )
            count("pending")
            continue
        score = fit_score(a["fit"])
        outcome, code = llm_outcome(score, a["fit"], llm)
        if outcome == "borderline" and llm.judge_borderline:
            borderline.append(
                JudgeTask(**task, fit=a["fit"], fit_score=score, judge_model=judge_model)
            )
            # stays pending until the judge has answered
            verdict, code = "pending", "awaiting_judge"
        elif outcome == "borderline":
            verdict = "needs_me"
        else:
            verdict = outcome
        updates.append(
            {
                "job_id": a["job_id"],
                "stage": "llm",
                "verdict": verdict,
                "reason_code": code,
                "fit_score": score,
                "fit": a["fit"],
                "models": models,
            }
        )
        count(verdict if verdict != "pending" else "borderline")
    await asyncio.to_thread(services.triage.update_llm, updates)
    return {"borderline": borderline, "counts": counts}


def route_judge(state: TriageState) -> list[Send] | Literal["finish"]:
    if not state.get("borderline"):
        return "finish"
    return [Send("judge", task) for task in state["borderline"]]


# --------------------------------------------------------------------------
# judge: ONE borderline job, LLM role "judge" — pure, cached
# --------------------------------------------------------------------------
def judge_cache_key(task: JudgeTask) -> str:
    raw = json.dumps(
        {
            "fit_key": fit_cache_key(task),
            "fit": task.get("fit"),
            "judge_model": task.get("judge_model"),
            "v": PROMPT_VERSION,
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


async def judge(task: JudgeTask, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    job, profile = await _job_and_profile(services, task["job_id"])
    jd = trim_jd(job["jd"], services.settings.triage.llm.max_jd_chars)
    async with services.budget.atrack("judge"):
        model = (await services.models.achat("judge")).with_structured_output(JudgeVerdict)
        verdict: JudgeVerdict = await model.ainvoke(
            judge_messages(profile, job, jd, task["fit"], task["fit_score"])
        )
    return {"judgements": [{"job_id": task["job_id"], "judge": verdict.model_dump()}]}


async def judge_failed(task: JudgeTask, error: NodeError) -> Command:
    exc = error.error
    record = {
        "job_id": task["job_id"],
        "error": f"{type(exc).__name__}: {exc}"[:300],
        "budget": isinstance(exc, BudgetExceeded),
    }
    return Command(update={"judgements": [record]}, goto="finish")


# --------------------------------------------------------------------------
# finish: judged verdicts + summary
# --------------------------------------------------------------------------
async def finish(state: TriageState, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    tasks = {t["job_id"]: t for t in state.get("borderline", [])}
    updates: list[dict] = []
    counts: dict[str, int] = {}
    for j in state.get("judgements", []):
        task = tasks[j["job_id"]]
        models = {"fit": task["model"], "judge": task["judge_model"]}
        if j.get("error"):
            code = "budget_exhausted" if j.get("budget") else "llm_error"
            verdict = "pending"  # the cached assessment makes the retry cheap
        else:
            verdict = j["judge"]["recommended"]
            code = f"judge_{verdict}"
        updates.append(
            {
                "job_id": j["job_id"],
                "stage": "judge",
                "verdict": verdict,
                "reason_code": code,
                "fit_score": task["fit_score"],
                "judge": j.get("judge"),
                "models": models,
            }
        )
        counts[verdict] = counts.get(verdict, 0) + 1
    await asyncio.to_thread(services.triage.update_llm, updates)

    total = dict(state.get("counts", {}))
    for key, value in counts.items():
        total[key] = total.get(key, 0) + value
    spent = await asyncio.to_thread(services.budget.spent_today)
    assessed = [a for a in state.get("assessments", []) if not a.get("error")]
    summary = {
        "considered": total.get("considered", 0),
        "qualified": total.get("qualified", 0),
        "needs_me": total.get("needs_me", 0),
        "skipped": total.get("skipped", 0),
        "pending": total.get("pending", 0),
        "llm_candidates": total.get("llm_candidates", 0),
        "assessed": len(assessed),
        "judged": len([j for j in state.get("judgements", []) if not j.get("error")]),
        "spent_usd": round(spent - state.get("spent_at_start", spent), 4),
    }
    await asyncio.to_thread(services.triage.finish_run, state["run_id"], summary)
    return {"summary": summary}
