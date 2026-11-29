"""The answers subgraph inside an application thread, end to end (fake network,
fake models, offline embeddings).

What this pins down (docs/learn/09-store-memory.md, 10-subgraphs.md):
* rules answer from facts; legal/salary never reach the LLM
* the LLM answers only what the judge confirms; the rest is ASKED, in ONE pause
* the pause inside the subgraph pauses the parent thread; resuming the parent
  resumes it; the parallel `tailor` branch is not run again
* your answers are saved in the Store and answer the next application
* invalid answers are asked again; rejecting at the pause ends the application
"""

from __future__ import annotations

import pytest

from jobhunt.answers.prompts import AnswerCheck, Proposal
from jobhunt.apply import driver
from jobhunt.apply import graph as graph_module
from jobhunt.apply.driver import open_graph
from tests.fakes import BagOfWordsEmbeddings, routed_model, structured
from tests.http_fakes import Routes, fake_http

PREFS = """
[triage.gates]
home_names = ["india"]
home_places = ["pune"]
"""
FACTS = """
[identity]
first_name = "Jane"
last_name = "Example"
email = "jane@example.com"
phone = "555 0100"

[work]
years_experience = "5"
notice_days = "30"

[work_authorization.home]
authorized = "Yes"
sponsorship = "No"

[eeo]
mode = "decline"
"""
PROFILE = "# Profile\n## Skills\nPython, SQL (expert: daily analytics queries), PySpark.\n"


def select(name: str, label: str, options: list[str], required: bool = True) -> dict:
    values = [{"label": o, "value": i} for i, o in enumerate(options)]
    field = {"name": name, "type": "multi_value_single_select", "values": values}
    return {"label": label, "required": required, "fields": [field]}


def text(name: str, label: str, required: bool = True) -> dict:
    return {"label": label, "required": required,
            "fields": [{"name": name, "type": "input_text", "values": []}]}  # fmt: skip


FORM = {
    "questions": [
        text("first_name", "First Name"),
        text("email", "Email"),
        {
            "label": "Resume/CV",
            "required": True,
            "fields": [
                {"name": "resume", "type": "input_file"},
                {"name": "resume_text", "type": "textarea"},
            ],
        },  # fmt: skip
        select("question_1", "Are you legally authorized to work in India?", ["Yes", "No"]),
        text("question_2", "What is your official notice period?"),
        select(
            "question_3",
            "How comfortable are you with writing SQL?",
            ["Beginner", "Intermediate", "Expert"],
        ),  # fmt: skip
        select("question_4", "What is your preferred location?", ["Pune", "Mumbai", "Bengaluru"]),
        text("question_5", "What is your expected salary in EUR?", required=False),
        text("question_6", "Twitter handle", required=False),
    ],
    "demographic_questions": {
        "questions": [
            {
                "id": 9,
                "label": "Gender",
                "required": False,
                "type": "multi_value_single_select",
                "answer_options": [
                    {"id": 1, "label": "Male"},
                    {"id": 2, "label": "Female"},
                    {"id": 3, "label": "Decline To Self Identify", "decline_to_answer": True},
                ],
            }  # fmt: skip
        ]
    },
}


def gh(job_no: int) -> str:
    return f"https://boards-api.greenhouse.io/v1/boards/acme/jobs/{job_no}?questions=true"


def seed(services, job_no: int) -> str:
    job_id = f"greenhouse:acme:{job_no}"
    posting = {
        "id": job_id, "source": "greenhouse", "external_id": str(job_no),
        "title": "Data Engineer", "company": "Acme", "location": "Pune, India",
        "url": "https://example.com/job", "jd": "Python, SQL.", "ats": "greenhouse",
        "board_token": "acme", "ats_job_id": str(job_no),
    }  # fmt: skip
    services.jobs.upsert_postings([posting], "d1")
    services.triage.save([{"job_id": job_id, "run_id": "t", "rules_version": "v", "stage": "llm",
                           "verdict": "qualified", "reason_code": "llm_fit", "fit_score": 80,
                           "fit": {"summary": "Data role.", "requirements": [],
                                   "dealbreakers": [], "rationale": ""}}])  # fmt: skip
    return job_id


@pytest.fixture
def setup(home, make_services):
    (home / "data" / "preferences.toml").write_text(PREFS, encoding="utf-8")
    (home / "data" / "facts.toml").write_text(FACTS, encoding="utf-8")
    (home / "data" / "profile.md").write_text(PROFILE, encoding="utf-8")
    fast = routed_model(
        {
            "comfortable": structured(
                Proposal, answer="Expert", confidence="high", evidence="SQL (expert)"
            ),  # fmt: skip
            "preferred location": structured(Proposal, answer="", confidence="low", evidence=""),
            "Twitter": structured(Proposal, answer="", confidence="low", evidence=""),
        }
    )
    judge = routed_model({"comfortable": structured(AnswerCheck, supported=True, reason="stated")})
    services = make_services(fast=fast, judge=judge, embeddings=BagOfWordsEmbeddings())
    routes = Routes({gh(1): FORM, gh(2): FORM, gh(3): FORM})
    return services, fast, judge, routes


async def test_one_pause_for_what_is_left_and_the_bank_remembers(setup, monkeypatch):
    services, fast, judge, routes = setup
    calls = {"tailor": 0}
    real_tailor = graph_module.tailor

    async def counting_tailor(state):
        calls["tailor"] += 1
        return await real_tailor(state)

    monkeypatch.setattr(graph_module, "tailor", counting_tailor)
    job1 = seed(services, 1)
    async with open_graph(services) as graph, fake_http(routes) as http:
        app = await driver.start(services, graph, job1, http=http)
        assert (app["stage"], app["waiting_kind"]) == ("waiting", "questions")
        payload = await driver.waiting_payload(graph, app)
        # exactly one question needs you; everything else was answered or left blank
        assert [q["id"] for q in payload["questions"]] == ["question_4"]
        assert "does not say" in payload["questions"][0]["why"]
        # legal and salary never went to the LLM
        assert set(fast.calls) == {"comfortable", "preferred location", "Twitter"}

        app = await driver.answer_questions(services, graph, app["id"], {"question_4": "mumbai"},
                                            http=http)  # fmt: skip
        assert (app["stage"], app["waiting_kind"]) == ("waiting", "approve")
        packet = (await driver.waiting_payload(graph, app))["packet"]
    items = {
        i["label"]: (i["answer"], i["source"], i["status"]) for i in packet["answers"]["items"]
    }
    assert items["First Name"] == ("Jane", "facts:identity.first_name", "ok")
    assert items["Resume/CV"][0] == "__RESUME__"
    assert items["Are you legally authorized to work in India?"][:2] == (
        "Yes",
        "facts:work_authorization.home.authorized",
    )
    assert items["What is your official notice period?"][0] == "30 days"
    assert items["How comfortable are you with writing SQL?"][:2] == ("Expert", "llm (checked)")
    assert items["What is your preferred location?"] == ("Mumbai", "you", "ok")
    assert items["What is your expected salary in EUR?"][2] == "skip"  # optional + sensitive
    assert items["Gender"][:2] == ("Decline To Self Identify", "facts:eeo.mode (decline)")
    assert calls["tailor"] == 1  # the parallel branch was not re-run after the pause

    # The next application asks nothing: your answer came back from the Store.
    job2 = seed(services, 2)
    async with open_graph(services) as graph, fake_http(routes) as http:
        app2 = await driver.start(services, graph, job2, http=http)
        assert app2["waiting_kind"] == "approve"
        items2 = {i["label"]: i for i in (await driver.waiting_payload(graph, app2))["packet"]
                  ["answers"]["items"]}  # fmt: skip
    assert items2["What is your preferred location?"]["answer"] == "Mumbai"
    assert items2["What is your preferred location?"]["source"] == "bank"
    assert fast.calls.count("preferred location") == 1  # not asked of the LLM again


async def test_invalid_answer_is_asked_again(setup):
    services, _, _, routes = setup
    job1 = seed(services, 1)
    async with open_graph(services) as graph, fake_http(routes) as http:
        app = await driver.start(services, graph, job1, http=http)
        app = await driver.answer_questions(services, graph, app["id"], {"question_4": "Delhi"},
                                            http=http)  # fmt: skip
        assert app["waiting_kind"] == "questions"
        payload = await driver.waiting_payload(graph, app)
        assert "is not one of" in payload["errors"][0]
        app = await driver.answer_questions(services, graph, app["id"], {"question_4": "Pune"},
                                            http=http)  # fmt: skip
    assert app["waiting_kind"] == "approve"


async def test_reject_at_the_questions_ends_the_application(setup):
    services, _, _, routes = setup
    job3 = seed(services, 3)
    async with open_graph(services) as graph, fake_http(routes) as http:
        app = await driver.start(services, graph, job3, http=http)
        with pytest.raises(driver.NotWaiting, match="jobhunt answer"):
            await driver.decide(services, graph, app["id"], "approve", http=http)
        done = await driver.decide(services, graph, app["id"], "reject", http=http)
    assert (done["stage"], done["outcome"]) == ("rejected", "rejected_at_questions")
