"""The triage graph end to end, with fake models (no network, no cost).

What these tests pin down (docs/learn/05-llm-nodes.md, 06-models-judges-cost.md):
* rules first: only jobs that pass every rule reach the LLM
* the verdict comes from code (fit score thresholds), the judge only for borderline
* a cache hit skips the model entirely; changing the prompt input misses
* an exhausted budget leaves jobs pending (not cached), retried next run
* --no-llm: rule "pass" becomes "qualified"
"""

from __future__ import annotations

import json

import pytest
from langgraph.cache.memory import InMemoryCache

from jobhunt.core.context import AppContext
from jobhunt.triage.graph import build
from jobhunt.triage.prompts import FitAssessment, JudgeVerdict
from tests.fakes import routed_model, structured
from tests.http_fakes import Routes, fake_http

PREFS = """
[triage.gates]
title_include = ["data engineer", "ml engineer"]
title_exclude = ['\\bsales\\b']
title_leadership = ['\\blead\\b']
max_years = 5
remote_required = true
home_names = ["india"]
home_places = ["bengaluru"]
remote_words = ["remote"]
onsite_ok_places = ["bengaluru"]
min_stack_score = 0.0

[triage.llm]
qualify_at = 70
skip_below = 45
"""

REMOTE = "Fully remote, open to candidates in India. Python, Spark. 3+ years of experience."


def posting(job_id: str, title: str, jd: str = REMOTE, location: str = "Remote", **kw) -> dict:
    return {"id": job_id, "source": "greenhouse", "external_id": job_id, "title": title,
            "company": "Acme", "location": location, "jd": jd, **kw}  # fmt: skip


def fit(*met: str, dealbreakers: list[str] | None = None):
    """A FitAssessment with one must-have per `met` value."""
    return structured(
        FitAssessment,
        summary="A data role.",
        requirements=[
            {"text": f"req {i}", "importance": "must", "met": m, "evidence": ""}
            for i, m in enumerate(met)
        ],
        dealbreakers=dealbreakers or [],
        rationale="Because.",
    )


def verdict(recommended: str):
    return structured(JudgeVerdict, corrections=[], recommended=recommended, reason="Checked.")


@pytest.fixture
def setup(home, make_services):
    (home / "data" / "preferences.toml").write_text(PREFS, encoding="utf-8")
    (home / "data" / "profile.md").write_text("# Profile\nPython, Spark, 4 years.", "utf-8")
    fast = routed_model(
        {
            "Strong Fit Data Engineer": fit("yes", "yes", "yes"),  # 100 -> qualified
            "Weak Fit Data Engineer": fit("no", "no", "partial"),  # 17 -> skipped
            "Borderline Data Engineer": fit("yes", "partial", "no"),  # 50 -> judge
            "Cleared ML Engineer": fit("yes", dealbreakers=["needs clearance"]),
        }
    )
    judge = routed_model({"Borderline Data Engineer": verdict("qualified")})
    services = make_services(fast=fast, judge=judge)
    services.jobs.upsert_postings(
        [
            posting("gh:a:1", "Sales Manager"),  # title gate
            posting("gh:a:2", "Strong Fit Data Engineer"),
            posting("gh:a:3", "Weak Fit Data Engineer"),
            posting("gh:a:4", "Borderline Data Engineer"),
            posting("gh:a:5", "Cleared ML Engineer"),
            posting("gh:a:6", "Data Engineer", jd=REMOTE + " 10+ years of experience"),
            posting("gh:a:7", "Lead Data Engineer"),  # needs_me (leadership)
            posting("gh:a:8", "Data Engineer", location="Berlin"),  # location
        ],
        "d1",
    )
    return services, fast, judge


async def run(services, *, cache=None, routes=None, **inputs):
    graph = build().compile(cache=cache)
    async with fake_http(routes or Routes()) as http:
        return await graph.ainvoke(inputs, context=AppContext(services=services, http=http))


def verdicts(services) -> dict[str, tuple[str, str]]:
    rows = services.jobs.conn.execute("SELECT job_id, verdict, reason_code FROM triage")
    return {r["job_id"]: (r["verdict"], r["reason_code"]) for r in rows}


async def test_rules_then_llm_then_judge(setup):
    services, fast, judge = setup
    out = await run(services)
    assert verdicts(services) == {
        "gh:a:1": ("skipped", "title_not_target"),
        "gh:a:2": ("qualified", "llm_fit"),
        "gh:a:3": ("skipped", "llm_low_fit"),
        "gh:a:4": ("qualified", "judge_qualified"),
        "gh:a:5": ("skipped", "llm_dealbreaker"),
        "gh:a:6": ("skipped", "years_exceed"),
        "gh:a:7": ("needs_me", "leadership_title"),
        "gh:a:8": ("skipped", "location_ineligible"),
    }
    s = out["summary"]
    assert (s["considered"], s["llm_candidates"], s["assessed"], s["judged"]) == (8, 4, 4, 1)
    assert (s["qualified"], s["needs_me"], s["skipped"], s["pending"]) == (2, 1, 5, 0)
    assert len(fast.calls) == 4 and judge.calls == ["Borderline Data Engineer"]
    assert s["spent_usd"] > 0  # fake usage is priced like real usage

    row = services.triage.get("gh:a:4")
    assert row["fit_score"] == 50 and row["judge"]["recommended"] == "qualified"
    assert row["stack_terms"] == {} and row["work_mode"] == "remote"

    # second run: everything decided under these settings -> nothing to do
    again = await run(services)
    assert again["summary"]["considered"] == 0 and len(fast.calls) == 4


async def test_profile_change_retriages_everything(setup, home):
    services, fast, _ = setup
    await run(services)
    (home / "data" / "profile.md").write_text("# Profile\nPython, Spark, 6 years.", "utf-8")
    again = await run(services)
    assert again["summary"]["considered"] == 8  # new profile: every verdict is stale
    assert len(fast.calls) == 8  # and the LLM is asked again (new cache key)


async def test_cache_skips_the_model_on_retriage(setup):
    services, fast, judge = setup
    cache = InMemoryCache()
    await run(services, cache=cache)
    assert len(fast.calls) == 4
    await run(services, cache=cache, retriage=True)
    assert len(fast.calls) == 4 and len(judge.calls) == 1  # all from the cache
    assert verdicts(services)["gh:a:4"] == ("qualified", "judge_qualified")
    # a changed job description is a different question: cache miss
    services.triage.set_job_text("gh:a:2", REMOTE + " Also Kafka and Flink, plus more detail.")
    await run(services, cache=cache, retriage=True)
    assert len(fast.calls) == 5


async def test_budget_exhausted_leaves_jobs_pending_and_retries(setup, make_services):
    services, fast, _judge = setup
    broke = make_services(cap=0.0, fast=fast, judge=_judge)
    cache = InMemoryCache()
    out = await run(broke, cache=cache)
    assert out["summary"]["pending"] == 4 and len(fast.calls) == 0
    pending = {k: v for k, v in verdicts(broke).items() if v[0] == "pending"}
    assert set(pending) == {"gh:a:2", "gh:a:3", "gh:a:4", "gh:a:5"}
    assert {v[1] for v in pending.values()} == {"budget_exhausted"}
    # next day, money again: the pending jobs are picked up; nothing was cached
    out = await run(services, cache=cache)
    assert out["summary"]["considered"] == 4 and len(fast.calls) == 4


async def test_rules_only(setup):
    services, fast, _ = setup
    out = await run(services, llm=False)
    assert out["summary"]["qualified"] == 4 and len(fast.calls) == 0
    assert verdicts(services)["gh:a:2"] == ("qualified", "rules_pass")


async def test_list_only_board_description_is_fetched(setup):
    services, fast, _ = setup
    services.jobs.upsert_postings(
        [
            posting("smartrecruiters:Acme:s1", "Strong Fit Data Engineer", jd="",
                    ats="smartrecruiters", board_token="Acme", ats_job_id="s1"),
            posting("smartrecruiters:Acme:s2", "Data Engineer", jd="",
                    ats="smartrecruiters", board_token="Acme", ats_job_id="s2"),
        ],
        "d2",
    )  # fmt: skip
    detail = "https://api.smartrecruiters.com/v1/companies/Acme/postings/"
    routes = Routes(
        {
            detail + "s1": {"jobAd": {"sections": {"jobDescription": {"text": REMOTE}}}},
            detail + "s2": 404,  # posting gone
        }
    )
    await run(
        services, routes=routes, job_ids=["smartrecruiters:Acme:s1", "smartrecruiters:Acme:s2"]
    )
    v = verdicts(services)
    assert v["smartrecruiters:Acme:s1"] == ("qualified", "llm_fit")
    assert v["smartrecruiters:Acme:s2"] == ("needs_me", "no_jd")
    assert services.jobs.job_text("smartrecruiters:Acme:s1") == REMOTE


async def test_missing_profile_fails_before_any_work(setup, home):
    services, _, _ = setup
    (home / "data" / "profile.md").unlink()
    from jobhunt.triage.profile import ProfileMissing

    with pytest.raises(ProfileMissing):
        await run(services)
    assert verdicts(services) == {}


def test_reasons_are_json_lists(setup):
    services, _, _ = setup
    services.triage.save([{"job_id": "gh:a:1", "run_id": "r", "rules_version": "v",
                           "stage": "rules", "verdict": "skipped", "reason_code": "x",
                           "reasons": ["a", "b"]}])  # fmt: skip
    raw = services.jobs.conn.execute("SELECT reasons FROM triage").fetchone()[0]
    assert json.loads(raw) == ["a", "b"]
