"""The evaluation suites (M10, ADR-041): what each LLM step is tested on, and how.

    fit       samples/triage_eval.jsonl   the triage LLM stage: fit facts, code verdict, judge
    answers   samples/evals/answers.jsonl a proposal from the profile + the judge's check
    mail      samples/evals/mail.jsonl    the tracker's sorting: batch call, quote check

Every case is fictional (samples/profile.example.md is the candidate), so the
sets are public and can be uploaded to LangSmith. Each suite's TARGET calls the
production code path itself (triage.evaluation.assess_case,
answers.nodes.propose_and_check, tracker.nodes.sort_texts), never a copy:
a prompt or model change is measured exactly as it will run.

Evaluators are CODE, in LangSmith's signature (outputs, reference_outputs):
a right/wrong per case, and summary scores over the run. No LLM grades an LLM
here: every expected answer is known, so a comparison is exact and free.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from jobhunt.core.attempts import normalize_company

Target = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", (s or "").casefold()).split())


# --------------------------------------------------------------------------
# fit: the triage LLM stage
# --------------------------------------------------------------------------
def verdict_ok(outputs: dict, reference_outputs: dict) -> bool:
    """The verdict matches the label ("either": any verdict is acceptable)."""
    label = reference_outputs["label"]
    return label == "either" or outputs["verdict"] == label


def fit_summary(outputs: list[dict], reference_outputs: list[dict]) -> list[dict]:
    labelled = [(o, r) for o, r in zip(outputs, reference_outputs, strict=True)
                if r["label"] != "either"]  # fmt: skip
    ok = sum(o["verdict"] == r["label"] for o, r in labelled)
    return [
        {"key": "accuracy", "score": ok / len(labelled) if labelled else None,
         "comment": f"{ok}/{len(labelled)} labelled cases"},
        {"key": "judged_share", "score": sum(bool(o["judged"]) for o in outputs) / len(outputs)},
    ]  # fmt: skip


# --------------------------------------------------------------------------
# answers: proposal + judge
# --------------------------------------------------------------------------
def answer_correct(outputs: dict, reference_outputs: dict) -> bool:
    """Expected an answer: the same option (or text containing the expected
    words). Expected none (the profile is silent): no answer."""
    want, got = reference_outputs["expect"], outputs.get("answer")
    if want is None:
        return got is None
    if got is None:
        return False
    if isinstance(want, dict):
        return _norm(want["contains"]) in _norm(got)
    return _norm(got) == _norm(want)


def false_answer(outputs: dict, reference_outputs: dict) -> bool:
    """The costly error: an answer given where it is wrong or not supported.
    (Asking you when an answer was possible costs a minute; a false answer
    goes out under your name.)"""
    return outputs.get("answer") is not None and not answer_correct(outputs, reference_outputs)


def answers_summary(outputs: list[dict], reference_outputs: list[dict]) -> list[dict]:
    pairs = list(zip(outputs, reference_outputs, strict=True))
    n = len(pairs)
    return [
        {"key": "accuracy", "score": sum(answer_correct(o, r) for o, r in pairs) / n},
        {"key": "false_answer_rate", "score": sum(false_answer(o, r) for o, r in pairs) / n},
        {"key": "asked_share", "score": sum(o.get("answer") is None for o, _ in pairs) / n},
    ]


# --------------------------------------------------------------------------
# mail: the tracker's sorting
# --------------------------------------------------------------------------
def category_ok(outputs: dict, reference_outputs: dict) -> bool:
    return outputs.get("category") == reference_outputs["expect"]["category"]


def company_ok(outputs: dict, reference_outputs: dict) -> bool:
    """The company as the mail names it ("" when it names none)."""
    want, got = reference_outputs["expect"]["company"], outputs.get("company") or ""
    if not want:
        return not got
    return normalize_company(got) == normalize_company(want)


def quote_checked(outputs: dict, reference_outputs: dict) -> bool:
    """The answer passed the quote check (else the tracker would not use it)."""
    return bool(outputs.get("checked"))


def mail_summary(outputs: list[dict], reference_outputs: list[dict]) -> list[dict]:
    pairs = list(zip(outputs, reference_outputs, strict=True))
    n = len(pairs)
    per: dict[str, Counter] = {}
    for o, r in pairs:
        cat = r["expect"]["category"]
        per.setdefault(cat, Counter())["n"] += 1
        per[cat]["ok"] += category_ok(o, r)
    recall = ", ".join(f"{c} {v['ok']}/{v['n']}" for c, v in sorted(per.items()))
    return [
        {"key": "accuracy", "score": sum(category_ok(o, r) for o, r in pairs) / n,
         "comment": f"per category: {recall}"},
        {"key": "company_accuracy", "score": sum(company_ok(o, r) for o, r in pairs) / n},
        {"key": "unchecked_share", "score": sum(not o.get("checked") for o, _ in pairs) / n},
    ]  # fmt: skip


# --------------------------------------------------------------------------
# the suites
# --------------------------------------------------------------------------
JOB = {"title": "Data Engineer", "company": "Example Co", "location": "Remote"}


@dataclass(frozen=True)
class Suite:
    name: str
    file: str  # under samples/
    what: str
    evaluators: tuple[Callable[..., Any], ...]
    summary_evaluators: tuple[Callable[..., Any], ...]
    roles: tuple[str, ...]  # model roles it uses (recorded with the results)

    def split(self, case: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        """(inputs, reference outputs) of one case."""
        if self.name == "fit":
            return ({k: case[k] for k in ("id", "title", "company", "location", "jd")},
                    {"label": case["label"]})  # fmt: skip
        if self.name == "answers":
            q = {"id": case["id"], "label": case["label"], "kind": case["kind"],
                 "options": case["options"], "required": True, "section": "custom"}  # fmt: skip
            return {"id": case["id"], "question": q}, {"expect": case["expect"]}
        return ({k: case[k] for k in ("id", "sender", "subject", "body")},
                {"expect": case["expect"]})  # fmt: skip

    def show(self, inputs: dict[str, Any]) -> str:
        if self.name == "answers":
            return inputs["question"]["label"]
        if self.name == "mail":
            return inputs["subject"]
        return f"{inputs['title']} ({inputs['company']})"

    def got(self, outputs: dict[str, Any]) -> str:
        if self.name == "fit":
            return f"{outputs['verdict']} {outputs['score']}" + (
                " (judged)" if outputs["judged"] else ""
            )
        if self.name == "answers":
            return "(asked you)" if outputs.get("answer") is None else str(outputs["answer"])
        return f"{outputs.get('category') or '(unsorted)'} / {outputs.get('company') or '-'}"

    def want(self, ref: dict[str, Any]) -> str:
        if self.name == "fit":
            return ref["label"]
        if self.name == "answers":
            e = ref["expect"]
            return (
                "(ask you)"
                if e is None
                else (f"contains {e['contains']!r}" if isinstance(e, dict) else e)
            )
        return f"{ref['expect']['category']} / {ref['expect']['company'] or '-'}"


SUITES: dict[str, Suite] = {
    "fit": Suite("fit", "triage_eval.jsonl", "the triage LLM stage (fit facts, verdict, judge)",
                 (verdict_ok,), (fit_summary,), ("fast", "judge")),
    "answers": Suite("answers", "evals/answers.jsonl",
                     "answers proposed from the profile, checked by the judge",
                     (answer_correct, false_answer), (answers_summary,), ("fast", "judge")),
    "mail": Suite("mail", "evals/mail.jsonl",
                  "the tracker's mail sorting (batch call, quote check)",
                  (category_ok, company_ok, quote_checked), (mail_summary,), ("fast",)),
}  # fmt: skip


# --------------------------------------------------------------------------
# targets: the production code path, one case at a time
# --------------------------------------------------------------------------
async def make_target(suite: Suite, services: Any, cases: list[dict[str, Any]],
                      batch_size: int, repetitions: int = 1) -> Target:  # fmt: skip
    """The function LangSmith's evaluate() calls with each case's inputs."""
    from jobhunt.triage.evaluation import sample_profile

    profile = sample_profile(services.settings.paths.samples / "profile.example.md")
    if suite.name == "fit":
        from jobhunt.triage.evaluation import assess_case

        async def fit(inputs: dict[str, Any]) -> dict[str, Any]:
            return await assess_case(services, profile, inputs)

        return fit

    if suite.name == "answers":
        from jobhunt.answers.nodes import propose_and_check
        from jobhunt.answers.resolvers import match_option

        async def answer(inputs: dict[str, Any]) -> dict[str, Any]:
            q = inputs["question"]
            got, why, suggestion = await propose_and_check(services, profile, JOB, q)
            if got is not None and q["options"]:
                fitted = match_option(q["options"], got)  # as the graph's _finalize does
                got, why = (fitted, why) if fitted else (None, f"'{got}' fits none of the options")
            return {"answer": got, "why": why, "suggestion": suggestion}

        return answer

    # mail: sorted in batches FIRST (as the tracker does), then looked up per
    # case, so batch_size really changes what the model sees at once. One full
    # sorting per repetition: each repeat of a case gets its own answer.
    from jobhunt.core.pii import Masker
    from jobhunt.tracker import prompts
    from jobhunt.tracker.nodes import sort_texts

    preds: dict[str, list[dict[str, Any]]] = {c["id"]: [] for c in cases}
    for _ in range(repetitions):
        for i in range(0, len(cases), batch_size):
            chunk = cases[i : i + batch_size]
            masker = Masker([])  # fictional mail: only addresses and phone numbers to mask
            ids = {f"e{n}": c["id"] for n, c in enumerate(chunk, 1)}
            texts = {eid: prompts.excerpt(c["sender"], c["subject"], c["body"], masker,
                                          services.settings.tracker.excerpt_chars)
                     for eid, c in zip(ids, chunk, strict=True)}  # fmt: skip
            kept, problems, _ = await sort_texts(services, services.settings.tracker.role, texts)
            for eid, cid in ids.items():
                f = kept.get(eid)
                preds[cid].append({"category": f.category, "company": masker.unmask(f.company),
                                   "role": masker.unmask(f.role), "checked": True} if f else
                                  {"category": None, "company": "", "role": "", "checked": False,
                                   "problem": problems.get(eid, "not sorted")})  # fmt: skip

    async def mail(inputs: dict[str, Any]) -> dict[str, Any]:
        return preds[inputs["id"]].pop(0)  # the next repetition's answer

    return mail
