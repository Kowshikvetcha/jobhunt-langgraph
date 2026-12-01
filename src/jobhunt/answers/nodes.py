"""Nodes of the answers subgraph (wiring: graph.py).

    collect_questions --Send x N--> resolve --> ask_you (ONE pause) --> save

`resolve` tries, in order, for ONE question:
  1. rules over your confirmed facts       (answers/resolvers.py)
  2. the bank of your past answers          (answers/bank.py, the Store)
  3. an LLM proposal, checked by a judge    (only non-sensitive questions)
and returns an item that is "ok", "ask" (required, nothing reliable) or
"skip" (optional, nothing reliable: left blank).

LEARN: the pause is NOT inside `resolve`. Interrupts in parallel Send tasks
would each pause separately; collecting everything first and asking ONCE in
`ask_you` gives you one list to answer (docs/learn/10-subgraphs.md).
"""

from __future__ import annotations

import asyncio
import datetime as dt
import functools
from typing import Any, Literal

from langgraph.runtime import Runtime
from langgraph.types import Send, interrupt

from jobhunt.answers import bank
from jobhunt.answers.dates import HINT as DATE_HINT
from jobhunt.answers.dates import to_date
from jobhunt.answers.facts import Facts, load_facts
from jobhunt.answers.prompts import AnswerCheck, Proposal, check_messages, propose_messages
from jobhunt.answers.questions import Question, fetch_questions
from jobhunt.answers.resolvers import (
    CONSENT,
    DECLINE,
    RESUME,
    Ask,
    Resolved,
    match_option,
    other_option,
    resolve,
)
from jobhunt.answers.state import AnswerItem, AnswersState, QuestionsReply, ResolveTask
from jobhunt.core.budget import BudgetExceeded
from jobhunt.core.context import AppContext, get_http, get_services
from jobhunt.triage.profile import ProfileMissing, load_fit_profile
from jobhunt.triage.rules import GateConfig

LLM_KINDS = ("text", "textarea", "select", "multiselect")


@functools.lru_cache(maxsize=4)
def _facts(path: str, _mtime: float) -> Facts:
    from pathlib import Path

    return load_facts(Path(path))


def facts_for(settings: Any) -> Facts:
    p = settings.paths.facts
    return _facts(str(p), p.stat().st_mtime if p.exists() else 0.0)


def bank_namespace(services: Any) -> tuple[str, str]:
    return bank.namespace(services.models.config("embeddings").model)


# --------------------------------------------------------------------------
# collect_questions
# --------------------------------------------------------------------------
async def collect_questions(state: AnswersState, runtime: Runtime[AppContext]) -> dict:
    if state.get("channel") == "handoff":
        # You fill this form yourself: nothing to answer here.
        return {"questions": [], "question_source": "none: you apply by hand"}
    reading = state.get("reading") or {}
    if reading.get("source") == "naukri":
        # M7: Naukri asks only after Apply. Its questions are the ones met in an
        # earlier try of this application (none the first time).
        return {"questions": list(reading.get("questions") or []), "from_page": True,
                "question_source": "Naukri's drawer (questions met after Apply)"}  # fmt: skip
    if reading.get("status") == "read":
        # M6c: the page itself is the list of questions (apply/channels/portal.py)
        by = " (read by the form agent)" if reading.get("source") == "form agent" else ""
        return {"questions": reading["questions"], "from_page": True,
                "question_source": f"the form on the page{by}"}  # fmt: skip
    http = await get_http(runtime)
    questions, where = await fetch_questions(http, state["job"])
    return {"questions": questions, "question_source": where}


def route_questions(state: AnswersState) -> list[Send] | Literal["ask_you"]:
    qs = state.get("questions") or []
    if not qs:
        return "ask_you"
    return [
        Send("resolve", ResolveTask(question=q, job=state["job"], order=i))
        for i, q in enumerate(qs)
    ]


# --------------------------------------------------------------------------
# resolve: ONE question
# --------------------------------------------------------------------------
def _item(
    q: Question, order: int, status: str, answer: Any, source: str, detail: str
) -> AnswerItem:
    return AnswerItem(
        id=q["id"], label=q["label"], kind=q["kind"], required=q["required"],
        options=q["options"], section=q["section"], status=status,  # type: ignore[typeddict-item]
        answer=answer, source=source, detail=detail, order=order,
    )  # fmt: skip


def _not_answered(q: Question, order: int, why: str, suggestion: Any = None) -> AnswerItem:
    # Required: ask you. Optional: leave it blank rather than guess.
    item = _item(q, order, "ask" if q["required"] else "skip", None, "", why)
    if suggestion:
        item["answer"] = suggestion  # shown to you as a suggestion, not used as is
    return item


def _plain_fact(source: str) -> bool:
    """A fact from data/facts.toml that may fall back to the form's "Other"
    option. Never salary, work authorization or self-identification: those
    are asked when no option fits."""
    return source.startswith("facts:") and not source.startswith(
        ("facts:salary", "facts:work_authorization", "facts:eeo")
    )


def _finalize(q: Question, order: int, answer: Any, source: str, detail: str = "") -> AnswerItem:
    """Fit the answer to the question's options; an answer that fits none is asked."""
    if q["kind"] == "date" and to_date(str(answer), dt.date.today()) is None:
        return _not_answered(q, order, f"'{answer}' ({source}) is not a date: {DATE_HINT}")
    if answer in (RESUME,) or not q["options"]:
        if answer == CONSENT:
            answer = "Yes"
        return _item(q, order, "ok", answer, source, detail)
    wanted = answer if isinstance(answer, list) else [answer]
    matched = [match_option(q["options"], str(a)) for a in wanted]
    if any(m is None for m in matched) and _plain_fact(source):
        matched = [
            m or other_option(q["options"], str(a)) for m, a in zip(matched, wanted, strict=True)
        ]
    if any(m is None for m in matched):
        if answer == DECLINE:
            return _not_answered(
                q, order, f"you decline self-identification ({source}), but no option declines"
            )
        return _not_answered(q, order, f"'{answer}' ({source}) fits none of the options")
    value = matched if q["kind"] == "multiselect" else matched[0]
    return _item(q, order, "ok", value, source, detail)


async def _profile_text(settings: Any) -> str:
    try:
        return (await asyncio.to_thread(load_fit_profile, settings)).text
    except ProfileMissing:
        return ""


async def rules_then_bank(
    q: Question, order: int, job: dict, services: Any, store: Any, profile: str
) -> tuple[AnswerItem | None, Any]:
    """Steps 1 and 2 for one question: rules over your facts, then your saved
    answers. Returns (an "ok" item or None, the rules' outcome).

    Also used after your approval, when Naukri asks a question in its drawer
    (apply/channels/naukri.py): there, ONLY these two steps may answer (ADR-036).
    """
    settings = services.settings
    facts = await asyncio.to_thread(facts_for, settings)
    cfg = GateConfig.from_settings(settings.triage)

    # 1. rules over confirmed facts
    outcome = resolve(q, facts, job, cfg, profile)
    if isinstance(outcome, Resolved):
        item = _finalize(q, order, outcome.answer, outcome.source, outcome.detail)
        return (item if item["status"] == "ok" else None), outcome
    sensitive = isinstance(outcome, Ask) and outcome.sensitive

    # 2. the bank (exact match only for sensitive questions)
    if store is not None:
        hit = await bank.lookup(
            store, bank_namespace(services), q["label"],
            min_score=settings.answers.bank_min_score, exact_only=sensitive,
        )  # fmt: skip
        if hit is not None:
            source = "bank" if hit.exact else f"bank ({hit.score:.2f})"
            item = _finalize(q, order, hit.answer, source, f"your answer to: {hit.question}")
            if item["status"] == "ok":
                return item, outcome
    return None, outcome


async def resolve_question(task: ResolveTask, runtime: Runtime[AppContext]) -> dict:
    services = await get_services(runtime)
    settings = services.settings
    q, job, order = task["question"], task["job"], task["order"]
    profile = await _profile_text(settings)

    # 1 + 2: rules over your facts, then your saved answers
    item, outcome = await rules_then_bank(q, order, job, services, runtime.store, profile)
    if item is not None:
        return {"resolved": [item]}
    if isinstance(outcome, Resolved):  # a rule answered, but no option fits it
        return {"resolved": [_finalize(q, order, outcome.answer, outcome.source, outcome.detail)]}
    if isinstance(outcome, Ask):
        return {"resolved": [_not_answered(q, order, outcome.why)]}

    # 3. an LLM proposal, checked by the judge
    if settings.answers.llm and profile and q["kind"] in LLM_KINDS:
        try:
            answer, why, suggestion = await propose_and_check(services, profile, job, q)
        except BudgetExceeded:
            return {"resolved": [_not_answered(q, order, "LLM budget reached for today")]}
        if answer is None:
            return {"resolved": [_not_answered(q, order, why, suggestion=suggestion)]}
        return {"resolved": [_finalize(q, order, answer, "llm (checked)", why)]}

    return {"resolved": [_not_answered(q, order, "no rule, saved answer or profile fact")]}


async def propose_and_check(services: Any, profile: str, job: dict,
                            q: Question) -> tuple[str | None, str, str | None]:  # fmt: skip
    """Step 3 alone: the `fast` model proposes from your profile, the `judge`
    checks every claim. (answer, its evidence, None) or (None, why not, a
    suggestion to show you). Also the target of `jobhunt eval answers` (M10).
    Raises BudgetExceeded."""
    async with services.budget.atrack("fast"):
        model = (await services.models.achat("fast")).with_structured_output(Proposal)
        proposal: Proposal = await model.ainvoke(propose_messages(profile, job, q))
    if proposal.confidence != "high" or not proposal.answer.strip():
        return None, "LLM: the profile does not say", None
    async with services.budget.atrack("judge"):
        judge = (await services.models.achat("judge")).with_structured_output(AnswerCheck)
        check: AnswerCheck = await judge.ainvoke(check_messages(profile, job, q, proposal.answer))
    if not check.supported:
        return None, f"judge: {check.reason}", proposal.answer
    return proposal.answer, proposal.evidence, None


# --------------------------------------------------------------------------
# ask_you: ONE pause for everything left
# --------------------------------------------------------------------------
def _validate(asks: list[AnswerItem], given: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    clean: dict[str, Any] = {}
    errors: list[str] = []
    for item in asks:
        value = given.get(item["id"])
        if value in (None, "", []):
            errors.append(f"{item['label']}: an answer is required")
            continue
        if item["kind"] == "date" and to_date(str(value), dt.date.today()) is None:
            errors.append(f"{item['label']}: '{value}' is not a date: {DATE_HINT}")
            continue
        if item["options"]:
            values = value if isinstance(value, list) else [value]
            matched = [match_option(item["options"], str(v)) for v in values]
            if any(m is None for m in matched):
                errors.append(f"{item['label']}: '{value}' is not one of {item['options']}")
                continue
            value = matched if item["kind"] == "multiselect" else matched[0]
        clean[item["id"]] = value
    return clean, errors


def ask_you(state: AnswersState) -> dict:
    asks = sorted((i for i in state.get("resolved", []) if i["status"] == "ask"),
                  key=lambda i: i["order"])  # fmt: skip
    if not asks:
        return {"given": {}}
    payload: dict[str, Any] = {
        "kind": "questions",
        "job": {k: state["job"].get(k) for k in ("title", "company", "location", "url")},
        "questions": [
            {"id": i["id"], "label": i["label"], "kind": i["kind"], "options": i["options"],
             "why": i["detail"], "suggestion": i["answer"]}
            for i in asks
        ],
    }  # fmt: skip
    # Same pattern as approve (chapter 08): the schema checks the shape; the
    # loop re-asks, with the errors, until every answer fits its question.
    while True:
        reply: QuestionsReply = interrupt(payload, response_schema=QuestionsReply)
        if reply.abandon:
            return {"abandoned": True, "given": {}}
        given, errors = _validate(asks, reply.answers)
        if not errors:
            return {"given": given}
        payload = {**payload, "errors": errors}


# --------------------------------------------------------------------------
# save: your answers into the bank; the subgraph's output
# --------------------------------------------------------------------------
async def save(state: AnswersState, runtime: Runtime[AppContext]) -> dict:
    items = sorted(state.get("resolved", []), key=lambda i: i["order"])
    if state.get("abandoned"):
        return {"answers": {"status": "abandoned", "source": state.get("question_source", ""),
                            "from_page": bool(state.get("from_page")), "items": items}}  # fmt: skip
    given = state.get("given") or {}
    services = await get_services(runtime)
    out: list[AnswerItem] = []
    for item in items:
        if item["id"] in given:
            item = {**item, "status": "ok", "answer": given[item["id"]], "source": "you",
                    "detail": ""}  # fmt: skip
            # LEARN: a side effect AFTER the pause, in its own node, and safe to
            # repeat: the key is the question's hash, so a re-run overwrites.
            if runtime.store is not None:
                await bank.save(runtime.store, bank_namespace(services), item["label"],
                                item["answer"], source="you")  # fmt: skip
        out.append(item)
    counts: dict[str, int] = {}
    for item in out:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {
        "answers": {
            "status": "complete",
            "source": state.get("question_source", ""),
            "from_page": bool(state.get("from_page")),
            "counts": counts,
            "items": out,
        }
    }
