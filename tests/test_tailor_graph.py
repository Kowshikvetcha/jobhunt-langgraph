"""The tailor subgraph end to end, with fake models (and one real PDF render).

What this pins down (docs/learn/11-workflow-patterns.md):
* a faithful draft passes the rules, then the judge, in one round
* findings go BACK to the writer (evaluator-optimizer), and the loop is bounded
* whatever still fails after the last round is reverted to your wording
* the judge is fail-closed (a skipped item counts as failing) and only runs
  on drafts that pass the rules
* no LLM (budget, setting, no JD) -> the deterministic baseline
* private values never reach a model; the files carry the real ones
* inside an application thread, a resume does not re-run tailoring
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

import pytest
from pydantic import Field

from jobhunt.apply import driver
from jobhunt.apply.driver import open_graph, thread_config
from jobhunt.core.context import AppContext
from jobhunt.tailor.graph import graph
from jobhunt.tailor.prompts import Draft, FactCheck
from jobhunt.tailor.render import render_pdf
from tests.fakes import BagOfWordsEmbeddings, FakeToolChatModel, structured

REPO = Path(__file__).resolve().parents[1]
JOB_ID = "greenhouse:acme:7"
JOB = {"title": "Data Engineer", "company": "Acme"}
JD = (
    "Data Engineer at Acme. Build streaming pipelines with Kafka and PySpark on AWS. "
    "Requirements: Python, PySpark, Airflow, Delta Lake, data quality. Kafka streaming a plus."
)
FACTS = """
[identity]
first_name = "Jane"
last_name = "Example"
email = "jane@example.com"
phone = "555 0100"
"""


class Recording(FakeToolChatModel):
    """A fake that also records every prompt it was sent."""

    seen: list[str] = Field(default_factory=list)

    def _generate(self, messages: list[Any], stop: Any = None, run_manager: Any = None,
                  **kwargs: Any) -> Any:  # fmt: skip
        self.seen.append("\n".join(str(m.content) for m in messages))
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def recording(*messages: Any) -> Recording:
    return Recording(messages=iter(messages), disable_streaming=True)


def b(text: str, *sources: str) -> dict:
    return {"text": text, "sources": list(sources)}


GOOD = dict(
    summary="Data engineer with 4 years of experience building streaming pipelines with "
    "PySpark and Airflow on AWS.",
    summary_sources=["s1", "r1.b1"],
    roles=[
        {"role_id": "r1", "bullets": [
            b("Built batch and streaming pipelines in Python, PySpark and Airflow on AWS "
              "(S3, Glue, EMR).", "r1.b1"),
            b("Designed a Delta Lake lakehouse that cut nightly processing time by 40%.", "r1.b2"),
            b("Wrote data-quality checks that run before every load.", "r1.b4"),
        ]},
        {"role_id": "r2", "bullets": [
            b("Automated weekly SQL and Python reporting, saving 6 hours of manual work per "
              "week.", "r2.b1"),
            b("Built Tableau dashboards for the credit-risk team.", "r2.b2"),
        ]},
    ],
    notes="Led with streaming pipelines and data quality, which the job stresses.",
)  # fmt: skip
ITEMS = ["summary", "r1.d1", "r1.d2", "r1.d3", "r2.d1", "r2.d2"]


def draft(**changes: Any) -> dict:
    """GOOD with some bullets replaced: draft(**{"r1.d2": "new text"})."""
    out = {**GOOD, "roles": [{**r, "bullets": [dict(x) for x in r["bullets"]]}
                             for r in GOOD["roles"]]}  # fmt: skip
    for bid, text in changes.items():
        rid, n = bid.split(".d")
        role = next(r for r in out["roles"] if r["role_id"] == rid)
        role["bullets"][int(n) - 1]["text"] = text
    return out


def verdicts(**bad: str) -> list[dict]:
    return [{"id": i, "supported": i not in bad, "problem": bad.get(i, "")} for i in ITEMS]


@pytest.fixture
def services(home, make_services):
    data = home / "data"
    shutil.copyfile(REPO / "samples" / "resume.example.md", data / "resume_source.md")
    shutil.copyfile(REPO / "samples" / "projects.example.json", data / "projects.json")
    (data / "facts.toml").write_text(FACTS, encoding="utf-8")
    (data / "private_values.txt").write_text("Example Retail Co\n", encoding="utf-8")

    def make(**kwargs: Any):
        s = make_services(embeddings=BagOfWordsEmbeddings(), **kwargs)
        s.settings.tailor.pdf = False
        s.jobs.upsert_postings(
            [{"id": JOB_ID, "source": "greenhouse", "external_id": "7", "title": JOB["title"],
              "company": JOB["company"], "location": "Remote",
              "url": "https://boards.greenhouse.io/acme/jobs/7", "jd": JD, "ats": "greenhouse",
              "board_token": None, "ats_job_id": None}],
            "d1",
        )  # fmt: skip
        return s

    return make


async def tailor(services: Any) -> dict:
    out = await graph.ainvoke({"job_id": JOB_ID, "job": JOB}, context=AppContext(services=services))
    return out["tailored"]


def read(home: Path, rel: str) -> str:
    return (home / rel).read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# the loop
# --------------------------------------------------------------------------
async def test_a_faithful_draft_passes_in_one_round(home, services):
    smart = recording(structured(Draft, **GOOD))
    judge = recording(structured(FactCheck, verdicts=verdicts()))
    t = await tailor(services(smart=smart, judge=judge))

    assert t["status"] == "tailored" and t["reason"] == "" and t["rounds"] == 1
    assert t["checks"] == [{"round": 1, "by": "judge", "problems": 0, "kinds": {}}]
    assert t["md"].endswith("/Jane_Example_Acme.md") and t["file"] == t["md"]  # pdf off
    md = read(home, t["md"])
    assert "Example Retail Co" in md  # the real value is back in the file...
    assert t["sha256"] == hashlib.sha256((home / t["file"]).read_bytes()).hexdigest()
    assert md.startswith("# Jane Q. Example")  # header copied verbatim
    assert "**Core stack for this role:** Kafka, PySpark" in md
    assert "Streaming Price Tracker" in md and "Document Q&A" not in md  # projects by tag
    assert GOOD["summary"] in md
    # ...but never reached a model: masked, and the header was not sent at all
    for prompt in smart.seen + judge.seen:
        assert "Example Retail Co" not in prompt and "jane.example@example.com" not in prompt
        assert "Jane Q. Example" not in prompt
    assert "[private-1]" in smart.seen[0]
    ch = t["changes"]
    assert ch["summary"]["after"] == GOOD["summary"] and ch["summary"]["status"] == "rewritten"
    r1 = ch["roles"][0]
    assert r1["role"].startswith("Data Engineer — Example Retail Co")
    assert [x["status"] for x in r1["bullets"]] == ["kept", "rewritten", "rewritten"]
    assert r1["dropped"] == ["Productionised two demand-forecasting models with MLflow and "
                             "scikit-learn."]  # fmt: skip
    assert "--- resume_source.md" in read(home, t["diff"])


async def test_findings_go_back_to_the_writer(services):
    bad = draft(**{"r1.d2": "Designed a Delta Lake lakehouse that cut processing time by 60%."})
    smart = recording(structured(Draft, **bad), structured(Draft, **GOOD))
    judge = recording(structured(FactCheck, verdicts=verdicts()))
    t = await tailor(services(smart=smart, judge=judge))

    assert t["status"] == "tailored" and t["rounds"] == 2
    assert [(c["by"], c["problems"], c["kinds"]) for c in t["checks"]] == [
        ("rules", 1, {"number": 1}), ("judge", 0, {})]  # fmt: skip
    # the second prompt carried the first draft and the finding
    assert "A CHECK FOUND THESE PROBLEMS" in smart.seen[1] and "r1.d2: states 60" in smart.seen[1]
    assert "cut processing time by 60%" in smart.seen[1]
    assert len(judge.seen) == 1  # the rule-failing draft never reached the judge


async def test_what_still_fails_after_the_last_round_is_reverted(home, services):
    bad = draft(**{"r1.d1": "Built pipelines in PySpark on AWS, deployed on Kubernetes."})
    smart = recording(structured(Draft, **bad), structured(Draft, **bad))
    judge = recording()  # must not be called: both drafts fail the rules
    t = await tailor(services(smart=smart, judge=judge))

    assert t["status"] == "tailored_with_reverts" and t["rounds"] == 2
    assert "1 item(s) failed" in t["reason"] and judge.seen == []
    md = read(home, t["md"])
    assert "Kubernetes" not in md
    assert "Built batch and streaming pipelines in Python, PySpark and Airflow on AWS (S3, Glue, " \
           "EMR)." in md  # fmt: skip
    r1 = t["changes"]["roles"][0]["bullets"]
    assert r1[0]["status"] == "reverted" and r1[1]["status"] == "rewritten"


async def test_a_judge_rejection_in_the_last_round_is_reverted(services):
    s = services(
        smart=recording(structured(Draft, **GOOD)),
        judge=recording(structured(FactCheck, verdicts=verdicts(**{"r1.d2": "'Designed' "
                                                                   "overstates"}))),
    )  # fmt: skip
    s.settings.tailor.max_rounds = 1
    t = await tailor(s)
    assert t["status"] == "tailored_with_reverts" and t["rounds"] == 1
    assert t["checks"][0]["kinds"] == {"judge": 1}
    texts = [x["text"] for x in t["changes"]["roles"][0]["bullets"]]
    assert "Designed a lakehouse with Delta Lake that cut nightly processing time by 40%." in texts


async def test_the_judge_is_fail_closed(services):
    partial = [v for v in verdicts() if v["id"] != "r2.d2"]  # judge skipped one item
    s = services(smart=recording(structured(Draft, **GOOD)),
                 judge=recording(structured(FactCheck, verdicts=partial)))  # fmt: skip
    s.settings.tailor.max_rounds = 1
    t = await tailor(s)
    assert t["status"] == "tailored_with_reverts"
    assert t["changes"]["roles"][1]["bullets"][1]["status"] == "reverted"


# --------------------------------------------------------------------------
# no LLM: the deterministic baseline
# --------------------------------------------------------------------------
async def test_budget_reached_uses_the_baseline(services):
    smart, judge = recording(), recording()
    t = await tailor(services(cap=0.0, smart=smart, judge=judge))
    assert t["status"] == "baseline" and "budget" in t["reason"]
    assert smart.seen == judge.seen == [] and t["rounds"] == 1
    statuses = {x["status"] for r in t["changes"]["roles"] for x in r["bullets"]}
    assert statuses == {"kept"}


async def test_llm_off_or_no_jd_uses_the_baseline(services):
    s = services(smart=recording(), judge=recording())
    s.settings.tailor.llm = False
    t = await tailor(s)
    assert (t["status"], t["rounds"]) == ("baseline", 0) and "off" in t["reason"]
    s.settings.tailor.llm = True
    s.jobs.conn.execute("DELETE FROM job_texts")
    s.jobs.conn.commit()
    t = await tailor(s)
    assert t["status"] == "baseline" and "no job description" in t["reason"]


async def test_no_master_resume(home, services):
    s = services(smart=recording(), judge=recording())
    (home / "data" / "resume_source.md").unlink()
    t = await tailor(s)
    assert t["status"] == "missing" and "resume_source.md" in t["reason"]
    assert not (home / "state" / "artifacts").exists()
    no_roles = "# Jane\n\n## Summary\n\nHi.\n"  # no Work Experience section
    (home / "data" / "resume_source.md").write_text(no_roles, encoding="utf-8")
    t = await tailor(s)
    assert t["status"] == "invalid" and "Work Experience" in t["reason"]


async def test_rendering_again_rewrites_the_same_files(home, services):
    first = await tailor(
        services(
            smart=recording(structured(Draft, **GOOD)),
            judge=recording(structured(FactCheck, verdicts=verdicts())),
        )
    )
    again = await tailor(
        services(
            smart=recording(structured(Draft, **GOOD)),
            judge=recording(structured(FactCheck, verdicts=verdicts())),
        )
    )
    assert first["md"] == again["md"] and first["sha256"] == again["sha256"]
    job_dir = home / "state" / "artifacts" / "resumes" / "greenhouse_acme_7"
    assert len(list(job_dir.iterdir())) == 1


async def test_pdf_with_a_real_headless_browser(home, services, tmp_path):
    try:
        await render_pdf("# probe", tmp_path / "probe.pdf", channel="chrome")
    except Exception as exc:  # no Chrome here: nothing to test
        pytest.skip(f"no headless Chrome: {exc}")
    s = services(smart=recording(structured(Draft, **GOOD)),
                 judge=recording(structured(FactCheck, verdicts=verdicts())))  # fmt: skip
    s.settings.tailor.pdf = True
    t = await tailor(s)
    assert t["pdf"] and t["pages"] == 1 and t["file"].endswith("/Jane_Example_Acme.pdf")
    data = (home / t["file"]).read_bytes()
    assert data.startswith(b"%PDF") and t["sha256"] == hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# inside the application thread
# --------------------------------------------------------------------------
async def test_in_an_application_a_resume_does_not_rerun_tailoring(home, services):
    # No phone in the facts: the parallel answers branch pauses for it.
    (home / "data" / "facts.toml").write_text(FACTS.replace('phone = "555 0100"\n', ""),
                                              encoding="utf-8")  # fmt: skip
    smart = recording(structured(Draft, **GOOD))  # ONE answer: a re-run would fail
    judge = recording(structured(FactCheck, verdicts=verdicts()))
    s = services(smart=smart, judge=judge)
    s.triage.save([{"job_id": JOB_ID, "run_id": "t1", "rules_version": "v", "stage": "llm",
                    "verdict": "qualified", "reason_code": "llm_fit", "reasons": [],
                    "fit_score": 80, "fit": {"summary": "fit", "dealbreakers": [],
                                             "rationale": "ok", "requirements": []}}])  # fmt: skip
    async with open_graph(s) as g:
        app = await driver.start(s, g, JOB_ID)
    assert app["waiting_kind"] == "questions"
    async with open_graph(s) as g:
        app = await driver.answer_questions(s, g, app["id"], {"phone": "555 0100"})
        assert app["waiting_kind"] == "approve"
        payload = await driver.waiting_payload(g, app)
        state = (await g.aget_state(thread_config(app))).values
    resume = payload["packet"]["resume"]
    assert resume["status"] == "tailored" and len(resume["sha256"]) == 64
    assert len(smart.seen) == 1 and len(judge.seen) == 1  # not re-run on resume
    assert any("tailor: tailored" in e for e in state["events"])
    assert "draft" not in state  # the subgraph's working state stays inside it
