"""The application graph and its driver: pauses, resumes, crashes, time travel.

Every `async with open_graph(...)` below opens a NEW checkpointer connection and
compiles a NEW graph object: the same as a separate CLI process. Nothing passes
between them except state/checkpoints.db and the applications table.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from langgraph.types import Command
from pydantic import ValidationError

from jobhunt.apply import driver
from jobhunt.apply import graph as graph_module
from jobhunt.apply.driver import Finished, open_graph, thread_config
from jobhunt.apply.submit import submit
from jobhunt.core.applications import AlreadyOpen, Busy
from tests.fakes import BagOfWordsEmbeddings

JOB = "greenhouse:acme:1"


def seed(services, job_id: str = JOB, verdict: str = "qualified") -> None:
    services.jobs.upsert_postings(
        [{"id": job_id, "source": "greenhouse", "external_id": job_id[-1], "title": "Data Engineer",
          "company": "Acme", "location": "Remote", "url": "https://boards.greenhouse.io/acme/jobs/1",
          "jd": "Python and Spark.", "ats": "greenhouse", "board_token": None,
          "ats_job_id": None}],
        "d1",
    )  # fmt: skip
    services.triage.save(
        [{"job_id": job_id, "run_id": "t1", "rules_version": "v", "stage": "llm",
          "verdict": verdict, "reason_code": "llm_fit" if verdict == "qualified"
          else "leadership_title", "reasons": ["a reason"], "fit_score": 80,
          "fit": {"summary": "A data role.", "dealbreakers": [], "rationale": "ok",
                  "requirements": [{"text": "Kafka", "importance": "must", "met": "no",
                                    "evidence": ""}]}}]
    )  # fmt: skip


FACTS = """
[identity]
first_name = "Jane"
last_name = "Example"
email = "jane@example.com"
phone = "555 0100"
linkedin = "https://linkedin.com/in/jane"
"""


@pytest.fixture
def services(home, make_services):
    # Every standard question is answered from facts: no questions pause, so
    # these tests stay about the thread itself (the answers flow has its own).
    (home / "data" / "facts.toml").write_text(FACTS, encoding="utf-8")
    s = make_services(embeddings=BagOfWordsEmbeddings())
    seed(s)
    return s


async def test_qualified_job_pauses_for_approval_then_finishes(services):
    async with open_graph(services) as graph:  # "process" 1: apply
        app = await driver.start(services, graph, JOB)
    assert (app["stage"], app["waiting_kind"], app["thread_id"]) == (
        "waiting",
        "approve",
        f"job:{JOB}:1",
    )
    async with open_graph(services) as graph:  # "process" 2: review
        payload = await driver.waiting_payload(graph, app)
    assert payload["packet"]["job"]["title"] == "Data Engineer"
    assert payload["packet"]["triage"]["gaps"] == ["Kafka"]
    assert payload["packet"]["mode"] == "dry_run" and len(payload["packet_hash"]) == 16

    async with open_graph(services) as graph:  # "process" 3: approve
        done = await driver.decide(services, graph, app["id"], "approve", "looks good")
        state = (await graph.aget_state(thread_config(app))).values
    assert (done["stage"], done["outcome"], done["decision_note"]) == (
        "done",
        "approved_dry_run",
        "looks good",
    )
    assert state["outcome"] == {"status": "approved_dry_run", "submitted": False}
    # load, read_form, tailor, form, prepare, approval, submit, record
    assert len(state["events"]) == 8
    assert state["answers"]["counts"] == {"ok": 6}  # every standard question from facts

    async with open_graph(services) as graph:  # a finished thread is never re-run
        with pytest.raises(Finished):
            await driver.decide(services, graph, app["id"], "approve")


async def test_reject_at_approval(services):
    async with open_graph(services) as graph:
        app = await driver.start(services, graph, JOB)
        done = await driver.decide(services, graph, app["id"], "reject", "wrong stack")
    assert (done["stage"], done["outcome"], done["decision_note"]) == (
        "rejected",
        "rejected_at_approval",
        "wrong stack",
    )


async def test_needs_me_job_pauses_for_review_first(home, make_services):
    (home / "data" / "facts.toml").write_text(FACTS, encoding="utf-8")
    services = make_services(embeddings=BagOfWordsEmbeddings())
    seed(services, "lever:acme:2", verdict="needs_me")
    seed(services, "lever:acme:3", verdict="needs_me")
    async with open_graph(services) as graph:
        a = await driver.start(services, graph, "lever:acme:2")
        assert a["waiting_kind"] == "review"
        payload = await driver.waiting_payload(graph, a)
        assert payload["triage"]["reason_code"] == "leadership_title"
        a = await driver.decide(services, graph, a["id"], "approve")
        assert (a["stage"], a["waiting_kind"]) == ("waiting", "approve")  # second pause

        b = await driver.start(services, graph, "lever:acme:3")
        b = await driver.decide(services, graph, b["id"], "reject", "not senior enough")
    assert (b["stage"], b["outcome"]) == ("rejected", "rejected_at_review")


async def test_invalid_answer_changes_nothing(services):
    async with open_graph(services) as graph:
        app = await driver.start(services, graph, JOB)
    async with open_graph(services) as graph:
        with pytest.raises(ValidationError):  # response_schema=Decision
            await driver.decide(services, graph, app["id"], "maybe")
        row = services.applications.get(app["id"])
        assert (row["stage"], row["last_error"]) == ("waiting", None)
        assert (await driver.waiting_payload(graph, app))["kind"] == "approve"


async def test_approval_for_another_packet_asks_again(services):
    async with open_graph(services) as graph:
        app = await driver.start(services, graph, JOB)
        app = await driver.decide(services, graph, app["id"], "approve", packet_hash="0123abcd")
        assert app["stage"] == "waiting"  # paused again, same node
        payload = await driver.waiting_payload(graph, app)
        assert "0123abcd" in payload["error"]
        done = await driver.decide(services, graph, app["id"], "approve")
    assert done["outcome"] == "approved_dry_run"


async def test_crash_then_continue_from_the_last_checkpoint(services, monkeypatch):
    calls = {"tailor": 0}
    real_tailor, real_prepare = graph_module.tailor, graph_module.prepare

    async def counting_tailor(state):
        calls["tailor"] += 1
        return await real_tailor(state)

    async def crashing_prepare(state):
        raise RuntimeError("power cut")

    monkeypatch.setattr(graph_module, "tailor", counting_tailor)
    monkeypatch.setattr(graph_module, "prepare", crashing_prepare)
    async with open_graph(services) as graph:
        with pytest.raises(RuntimeError, match="power cut"):
            await driver.start(services, graph, JOB)
    row = services.applications.get(1)
    assert row["stage"] == "running" and "power cut" in row["last_error"]
    assert row["lease_owner"] is None  # released even though the run failed

    monkeypatch.setattr(graph_module, "prepare", real_prepare)  # "fixed and restarted"
    async with open_graph(services) as graph:
        app = await driver.continue_(services, graph, 1)
    assert (app["stage"], app["waiting_kind"], app["last_error"]) == ("waiting", "approve", None)
    assert calls["tailor"] == 1  # finished steps were not run again


async def test_lease_blocks_a_second_runner(services):
    async with open_graph(services) as graph:
        app = await driver.start(services, graph, JOB)
        assert services.applications.take_lease(app["id"], "scheduled-run:42")
        with pytest.raises(Busy, match="scheduled-run:42"):
            await driver.decide(services, graph, app["id"], "approve")
        services.applications.release_lease(app["id"], "scheduled-run:42")
        assert (await driver.decide(services, graph, app["id"], "approve"))["stage"] == "done"


async def test_one_open_attempt_per_job_and_new_thread_per_attempt(services):
    async with open_graph(services) as graph:
        first = await driver.start(services, graph, JOB)
        with pytest.raises(AlreadyOpen):
            await driver.start(services, graph, JOB)
        await driver.decide(services, graph, first["id"], "reject")
        second = await driver.start(services, graph, JOB)
    assert (second["attempt"], second["thread_id"]) == (2, f"job:{JOB}:2")


async def test_history_and_a_fork_rerun_side_effects(services):
    async with open_graph(services) as graph:
        app = await driver.start(services, graph, JOB)
        await driver.decide(services, graph, app["id"], "approve")
        hist = await driver.history(graph, app)
        assert hist[0]["next"] == [] and hist[-1]["source"] == "input"
        assert all(h["graph_version"] == graph_module.GRAPH_VERSION for h in hist)
        waiting = next(h for h in hist if h["waiting"] == ["approve"])
        then = await driver.state_at(graph, app, waiting["checkpoint_id"])
        assert "approval" not in then and then["packet_hash"]

        # Time travel: fork from the paused checkpoint and answer differently.
        cfg = thread_config(app, waiting["checkpoint_id"])
        forked = await graph.aupdate_state(cfg, {"events": ["forked"]})
        await graph.ainvoke(Command(resume={"decision": "reject"}), forked)
    # The fork re-ran `record`, which wrote the domain row: exactly why the CLI
    # only READS history for application threads (in M6b a fork could submit).
    assert services.applications.get(app["id"])["outcome"] == "rejected_at_approval"


async def test_prune_deletes_checkpoints_but_keeps_the_record(services):
    async with open_graph(services) as graph:
        app = await driver.start(services, graph, JOB)
        await driver.decide(services, graph, app["id"], "approve")
        services.applications._conn.execute(
            "UPDATE applications SET updated_at = '2020-01-01T00:00:00Z'"
        )
        services.applications._conn.commit()
        assert await driver.prune(services, graph, days=30) == [app["id"]]
        assert (await graph.aget_state(thread_config(app))).values == {}
    assert services.applications.get(app["id"])["outcome"] == "approved_dry_run"


async def test_submit_is_live_only_if_thread_and_run_both_say_so():
    base = {"approval": {"packet_hash": "h"}, "packet_hash": "h"}

    async def outcome(state_mode: str, run_mode: str) -> str:
        state = {**base, "mode": state_mode}
        runtime = SimpleNamespace(context=SimpleNamespace(mode=run_mode))
        return (await submit(state, runtime))["outcome"]["status"]

    assert await outcome("dry_run", "live") == "approved_dry_run"
    assert await outcome("live", "dry_run") == "approved_dry_run"
    # live and live, but no applications row to track an attempt: refused (M6b)
    assert await outcome("live", "live") == "refused"
    changed = {**base, "mode": "live", "packet_hash": "other"}
    runtime = SimpleNamespace(context=SimpleNamespace(mode="live"))
    assert (await submit(changed, runtime))["outcome"]["status"] == "refused"


def test_studio_graph_compiles():
    nodes = set(graph_module.graph.get_graph().nodes)
    assert {"load_job", "review", "tailor", "answers", "prepare", "approve", "record"} <= nodes
