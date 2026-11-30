"""The daily run (M9, ADR-039): every step in order, caps per channel, one
failing step never stops the next, a time limit per step, one run at a time,
queued decisions applied, the status written, and a notification.

No network: a fake HTTP client, no boards or feeds, fake models; the jobs it
applies to are on a site with no filler, so every thread pauses for a hand-off.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

import pytest

from jobhunt import runner
from jobhunt.apply import driver
from jobhunt.apply import graph as graph_module
from jobhunt.core.browser import FileLock
from jobhunt.core.jobs import utc_now
from jobhunt.triage.nodes import triage_version
from jobhunt.triage.rules import GateConfig
from tests.fakes import BagOfWordsEmbeddings
from tests.http_fakes import Routes, fake_http

PDF = b"%PDF-1.4 a resume"


@pytest.fixture
def services(home, make_services, monkeypatch):
    s = make_services(embeddings=BagOfWordsEmbeddings())
    s.settings.discover.feeds = []
    s.settings.triage.llm.enabled = False  # rules only: no profile, no model
    s.settings.caps.portal_per_day = 2
    s.settings.browser.cdp_url = "http://127.0.0.1:1"  # never your real automation Chrome
    # Verdicts stamped with today's rules: the run's triage step leaves them be.
    version = triage_version(GateConfig.from_settings(s.settings.triage).version, False, "")
    for n in range(1, 5):
        job_id = f"workday:acme:{n}"
        posting = {"id": job_id, "source": "workday", "external_id": str(n), "ats": "workday",
                   "title": f"Data Engineer {n}", "company": f"Acme {n}",
                   "url": f"https://acme.example.com/{n}"}  # fmt: skip
        s.jobs.upsert_postings([posting], "d1")
        fit = {"summary": "fit", "dealbreakers": [], "rationale": "ok", "requirements": []}
        s.triage.save([{"job_id": job_id, "run_id": "t1", "rules_version": version, "stage": "llm",
                        "verdict": "qualified", "reason_code": "llm_fit", "reasons": [],
                        "fit_score": 90 - n, "fit": fit}])  # fmt: skip
    pdf = home / "state" / "artifacts" / "resumes" / "x" / "r.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(PDF)

    async def fake_tailor(state):
        t = {"status": "tailored", "pdf": True, "file": "state/artifacts/resumes/x/r.pdf",
             "sha256": hashlib.sha256(PDF).hexdigest()}  # fmt: skip
        return {"tailored": t, "events": [f"{utc_now()} tailor: tailored (test)"]}

    monkeypatch.setattr(graph_module, "tailor", fake_tailor)
    toasts: list[tuple[str, str]] = []
    monkeypatch.setattr(runner.notify, "toast", lambda root, t, b="": toasts.append((t, b)) or True)
    s.toasts = toasts  # type: ignore[attr-defined]
    return s


async def run(services: Any, **kw: Any) -> dict:
    async with fake_http(Routes({})) as http:
        return await runner.run_daily(services, http=http, **kw)


# --------------------------------------------------------------------------
async def test_a_run_goes_through_every_step_and_says_what_waits(services):
    status = await run(services)

    assert [s["name"] for s in status["steps"]] == ["discover", "triage", "continue", "apply",
                                                    "requests", "track"]  # fmt: skip
    by = {s["name"]: s for s in status["steps"]}
    assert by["track"]["status"] == "skipped"  # no Gmail token
    assert by["apply"]["detail"].startswith("started 2 portal + 0 Naukri (dry_run)")
    assert status["ok"] and status["waiting"] == {"handoff": 2}  # cap 2: the best two
    started = {a["job_id"] for a in services.applications.listing()}
    assert started == {"workday:acme:1", "workday:acme:2"}
    saved = json.loads(services.settings.paths.run_status.read_text(encoding="utf-8"))
    assert saved["finished"] == status["finished"]
    assert services.toasts == [
        ("jobhunt: 2 decision(s) wait for you", "2 handoff · jobhunt console")
    ]


async def test_the_daily_cap_holds_across_runs(services):
    await run(services)
    again = await run(services)
    assert "started 0 portal" in {s["name"]: s for s in again["steps"]}["apply"]["detail"]
    assert len(services.applications.listing()) == 2
    assert len(services.settings.paths.run_history.read_text().splitlines()) == 2


async def test_a_failing_step_is_recorded_and_the_run_goes_on(services, monkeypatch):
    async def boom(ctx, report):
        raise RuntimeError("triage exploded")

    monkeypatch.setitem(runner.STEPS, "triage", boom)
    status = await run(services, steps=["triage", "apply"])
    assert status["problems"] == ["triage: RuntimeError: triage exploded"] and not status["ok"]
    assert status["steps"][1]["status"] == "ok"  # apply still ran
    assert services.toasts[0][0] == "jobhunt: 1 problem(s)"


async def test_a_step_that_runs_too_long_is_stopped(services, monkeypatch):
    async def slow(ctx, report):
        await asyncio.sleep(30)

    monkeypatch.setitem(runner.STEPS, "discover", slow)
    services.settings.runner.step_minutes["discover"] = 0.01  # 0.6 s
    status = await run(services, steps=["discover"])
    assert status["steps"][0]["status"] == "timeout"
    assert status["problems"] == ["discover: stopped after 0.01 min"]


async def test_only_one_run_at_a_time(services):
    lock = FileLock(services.settings.paths.runner_lock)
    assert lock.try_acquire()
    try:
        with pytest.raises(runner.RunnerBusy):
            await run(services)
    finally:
        lock.release()


async def test_naukri_waits_when_the_automation_chrome_is_not_running(services):
    services.settings.naukri.enabled = True
    status = await run(services, steps=["discover", "apply"])
    assert any("Naukri skipped" in p and "chrome_command is empty" in p for p in status["problems"])
    assert "0 Naukri" in status["steps"][1]["detail"]


async def test_a_stopped_application_is_continued(services, monkeypatch):
    calls = {"n": 0}
    real = graph_module.tailor

    async def flaky(state):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("the PDF printer was busy")
        return await real(state)

    monkeypatch.setattr(graph_module, "tailor", flaky)
    services.settings.caps.portal_per_day = 1
    first = await run(services, steps=["apply"])
    assert "the PDF printer was busy" in first["problems"][0]
    [stuck] = services.applications.stuck()
    status = await run(services, steps=["continue"])
    assert status["steps"][0]["detail"] == "1 of 1 continued"
    assert services.applications.get(stuck["id"])["waiting_kind"] == "handoff"


async def test_queued_decisions_are_applied_and_live_approvals_never(services):
    await run(services, steps=["apply"])
    a, b = services.applications.listing()
    services.applications.queue_request(a["id"], "handoff", {"done": "skipped", "note": ""})
    status = await run(services, steps=["requests"])
    assert status["steps"][0]["detail"] == "1 of 1 queued decision(s) applied"
    assert services.applications.get(a["id"])["outcome"] == "skipped_by_you"
    assert services.applications.open_requests() == []

    live = services.applications.create("workday:acme:3", "live", "v")
    req = {"application_id": live["id"], "kind": "decide",
           "payload": {"decision": "approve", "packet_hash": "x"}}  # fmt: skip
    async with driver.open_graph(services) as graph:
        with pytest.raises(driver.LiveNeedsYou):
            await driver.apply_request(services, graph, req)


def test_toast_text():
    assert runner.toast_text({"problems": [], "waiting": {}}) is None
    title, body = runner.toast_text({"problems": ["discover: x", "apply: y"], "waiting": {"a": 1}})
    assert title == "jobhunt: 2 problem(s)" and body == "discover: x\napply: y"
