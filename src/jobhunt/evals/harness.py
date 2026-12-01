"""Running an evaluation suite (M10, ADR-041): LangSmith's evaluator API, results kept here.

    report = await run_suite(services, "mail", batch_size=6)
    report = await run_suite(services, "fit", langsmith=True)   # needs LANGSMITH_API_KEY

LEARN: `langsmith.aevaluate(target, data, evaluators, summary_evaluators)` is
the evaluation loop: run the target on every example (in parallel up to
max_concurrency, `num_repetitions` times), run each evaluator on (outputs,
reference outputs), then the summary evaluators on all of them. `data` may be
a LangSmith dataset's name, or a plain list of Examples; with
`upload_results=False` nothing leaves the machine and no API key is needed.
So the same code is a local check after every prompt change and, with a key,
a LangSmith experiment you can compare with earlier ones in its UI.

Every run is also saved in state/evals/<suite>/<time>.json, and compared with
the previous run: which cases flipped from right to wrong, or back.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import os
import uuid
import warnings
from pathlib import Path
from typing import Any

from jobhunt.core.jobs import utc_now
from jobhunt.evals.suites import SUITES, Suite, make_target

NAMESPACE = uuid.UUID("4f3b8f6e-1c0d-4a7e-9a55-6a2c2f0b7d10")  # stable example ids


class EvalSetupError(RuntimeError):
    """The suite cannot run as asked (no API key for LangSmith, an unknown suite)."""


def load_cases(samples: Path, suite: Suite) -> list[dict[str, Any]]:
    path = samples / suite.file
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]  # fmt: skip


def to_examples(suite: Suite, cases: list[dict[str, Any]]) -> list[Any]:
    """The cases as LangSmith Examples, without a LangSmith dataset (local runs)."""
    from langsmith import schemas

    dataset_id = uuid.uuid5(NAMESPACE, suite.name)
    now = dt.datetime.now(dt.UTC)
    out = []
    for case in cases:
        inputs, ref = suite.split(case)
        out.append(schemas.Example(id=uuid.uuid5(NAMESPACE, f"{suite.name}:{case['id']}"),
                                   dataset_id=dataset_id, inputs=inputs, outputs=ref,
                                   metadata={"case": case["id"]}, created_at=now))  # fmt: skip
    return out


def versions(suite: Suite, services: Any, batch_size: int) -> dict[str, Any]:
    """What the run measured: prompt versions, thresholds, models. Recorded with
    the results, so two runs can be told apart."""
    from jobhunt.answers.prompts import PROMPT_VERSION as ANSWERS
    from jobhunt.tracker.prompts import PROMPT_VERSION as MAIL
    from jobhunt.triage.prompts import PROMPT_VERSION as FIT

    s = services.settings
    models = {r: services.models.config(r).model for r in suite.roles}
    meta: dict[str, Any] = {"suite": suite.name, "models": models}
    if suite.name == "fit":
        meta.update(
            prompt=FIT, qualify_at=s.triage.llm.qualify_at, skip_below=s.triage.llm.skip_below
        )
    elif suite.name == "answers":
        meta.update(prompt=ANSWERS)
    else:
        meta.update(prompt=MAIL, batch_size=batch_size)
    return meta


def sync_dataset(client: Any, name: str, suite: Suite, cases: list[dict[str, Any]]) -> str:
    """Create the LangSmith dataset, or add the cases it lacks (by case id)."""
    if client.has_dataset(dataset_name=name):
        ds = client.read_dataset(dataset_name=name)
        have = {(e.metadata or {}).get("case") for e in client.list_examples(dataset_id=ds.id)}
    else:
        ds = client.create_dataset(name, description=f"jobhunt: {suite.what} (fictional cases)")
        have = set()
    new = [c for c in cases if c["id"] not in have]
    if new:
        pairs = [suite.split(c) for c in new]
        client.create_examples(
            inputs=[p[0] for p in pairs], outputs=[p[1] for p in pairs],
            metadata=[{"case": c["id"]} for c in new], dataset_id=ds.id,
        )  # fmt: skip
    return name


def _summary(suite: Suite, rows: list[dict[str, Any]]) -> dict[str, Any]:
    good = [r for r in rows if not r["error"]]
    out: dict[str, Any] = {}
    if good:
        outs, refs = [r["outputs"] for r in good], [r["reference"] for r in good]
        for fn in suite.summary_evaluators:
            for item in fn(outs, refs):
                out[item["key"]] = {"score": item["score"], "comment": item.get("comment", "")}
    out["errors"] = {"score": len(rows) - len(good), "comment": ""}
    return out


def _primary(suite: Suite) -> str:
    return suite.evaluators[0].__name__


def compare(previous: dict[str, Any] | None, report: dict[str, Any]) -> list[dict[str, Any]]:
    """Cases whose main score changed since the previous run."""
    if not previous:
        return []
    key = report["primary"]

    def by_case(rep: dict[str, Any]) -> dict[str, float]:
        acc: dict[str, list[float]] = {}
        for r in rep["rows"]:
            acc.setdefault(r["case"], []).append(float(bool(r["scores"].get(key))))
        return {c: sum(v) / len(v) for c, v in acc.items()}

    before, now = by_case(previous), by_case(report)
    return [{"case": c, "before": before[c], "now": now[c]}
            for c in sorted(now) if c in before and before[c] != now[c]]  # fmt: skip


def last_report(folder: Path) -> dict[str, Any] | None:
    files = sorted(folder.glob("*.json")) if folder.exists() else []
    return json.loads(files[-1].read_text(encoding="utf-8")) if files else None


async def run_suite(services: Any, name: str, *, langsmith: bool = False,
                    batch_size: int | None = None, repetitions: int = 1,
                    concurrency: int = 4) -> dict[str, Any]:  # fmt: skip
    from langsmith.evaluation import aevaluate

    if name not in SUITES:
        raise EvalSetupError(f"unknown suite {name!r} (known: {', '.join(SUITES)})")
    suite, s = SUITES[name], services.settings
    cases = load_cases(s.paths.samples, suite)
    bs = batch_size or s.tracker.batch_size
    started = utc_now()
    spent0 = await asyncio.to_thread(services.budget.spent_today)
    target = await make_target(suite, services, cases, bs, repetitions)
    meta = versions(suite, services, bs)
    common: dict[str, Any] = dict(
        evaluators=list(suite.evaluators), summary_evaluators=list(suite.summary_evaluators),
        max_concurrency=concurrency, num_repetitions=repetitions, metadata=meta,
    )  # fmt: skip
    if langsmith:
        if not os.environ.get("LANGSMITH_API_KEY"):
            raise EvalSetupError("--langsmith needs LANGSMITH_API_KEY in .env; without it the "
                                 "run stays local (drop --langsmith)")  # fmt: skip
        from jobhunt.core.tracing import make_client

        client = make_client(s)  # with the anonymizer (ADR-007), though every case is fictional
        data = await asyncio.to_thread(sync_dataset, client, f"jobhunt-{name}", suite, cases)
        res = await aevaluate(target, data=data, client=client,
                              experiment_prefix=f"jobhunt-{name}", **common)  # fmt: skip
    else:
        from langsmith import tracing_context

        # LEARN: upload_results=False keeps the TARGET's runs here, but LangSmith
        # still traces every EVALUATOR call to its "evaluators" project unless
        # told not to (found by this milestone's first test run: 401s from
        # api.smith.langchain.com). A local run must not reach the network at all.
        # And the target runs in a "local" tracing mode that LangChain's own
        # tracer reads as "on", so the model calls INSIDE it were uploaded too:
        # the target itself runs with tracing off.
        inner = target

        async def offline(inputs: dict[str, Any]) -> dict[str, Any]:
            with tracing_context(enabled=False):
                return await inner(inputs)

        with warnings.catch_warnings(), tracing_context(enabled=False):
            warnings.filterwarnings("ignore", message=".*upload_runs.*beta")
            res = await aevaluate(offline, data=to_examples(suite, cases), upload_results=False,
                                  disable_evaluator_tracing=True, **common)  # fmt: skip
    rows = []
    async for r in res:
        ex, run = r["example"], r["run"]
        rows.append({
            "case": ex.inputs["id"], "inputs": ex.inputs, "reference": ex.outputs,
            "outputs": run.outputs or {}, "error": run.error,
            "scores": {e.key: e.score for e in r["evaluation_results"]["results"]},
        })  # fmt: skip
    rows.sort(key=lambda r: r["case"])
    spent = await asyncio.to_thread(services.budget.spent_today) - spent0
    report: dict[str, Any] = {
        "suite": name, "started": started, "finished": utc_now(),
        "mode": "langsmith" if langsmith else "local",
        "experiment": getattr(res, "experiment_name", None) if langsmith else None,
        "repetitions": repetitions, "meta": meta, "cost_usd": round(spent, 4),
        "primary": _primary(suite), "summary": _summary(suite, rows), "rows": rows,
    }  # fmt: skip
    folder = s.paths.state / "evals" / name
    report["flipped"] = compare(await asyncio.to_thread(last_report, folder), report)
    await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True)
    stamp = started.replace(":", "").replace("-", "")
    path = folder / f"{stamp}.json"
    await asyncio.to_thread(path.write_text, json.dumps(report, indent=1, default=str),
                            encoding="utf-8")  # fmt: skip
    report["path"] = str(path)
    return report
