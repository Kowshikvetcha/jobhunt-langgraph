"""core/jobs.py: idempotent job upserts and the board registry rules."""

from __future__ import annotations

from jobhunt.core.jobs import RETIRE_AFTER_NOT_FOUND, JobsRepo


def posting(job_id: str, jd: str = "", **extra) -> dict:
    return {
        "id": job_id,
        "source": "greenhouse",
        "external_id": job_id.rsplit(":", 1)[-1],
        "title": "Engineer",
        "jd": jd,
        **extra,
    }


def result(source_id: str, status: str, origin: str, seen: int = 0, **extra) -> dict:
    ats, token = source_id.split(":", 1)
    return {
        "source_id": source_id,
        "kind": "board",
        "name": ats,
        "token": token,
        "origin": origin,
        "round": 1 if origin == "candidate" else 0,
        "status": status,
        "jobs_seen": seen,
        "jobs_new": seen,
        "error": None,
        "duration_ms": 5,
        **extra,
    }


def test_upsert_counts_new_once_and_never_shortens_jd(jobs_repo: JobsRepo):
    full = "a long job description " * 20
    assert jobs_repo.upsert_postings([posting("gh:a:1", full), posting("gh:a:2")], "run1") == (2, 2)
    # the same posting listed twice in one batch counts once
    assert jobs_repo.upsert_postings([posting("gh:a:3"), posting("gh:a:3")], "run1") == (1, 1)
    # next run: nothing new; a snippet does not replace the full JD
    assert jobs_repo.upsert_postings([posting("gh:a:1", "snippet")], "run2") == (1, 0)
    row = jobs_repo.recent_jobs(10, run_id="run1")
    assert {r["id"] for r in row} == {"gh:a:1", "gh:a:2", "gh:a:3"}
    texts = dict(jobs_repo.new_job_texts("run1", ["long job"]))
    assert full in texts["gh:a:1"]


def test_unchanged_posting_is_touched_at_most_once_a_day(tmp_path):
    from jobhunt.core.db import open_domain_db

    clock = ["2026-11-29T08:00:00Z"]
    repo = JobsRepo(open_domain_db(tmp_path / "t.db"), now=lambda: clock[0])
    repo.upsert_postings([posting("gh:a:1")], "r1")

    def last_seen() -> str:
        return repo._conn.execute("SELECT last_seen FROM jobs").fetchone()[0]

    clock[0] = "2026-11-29T20:00:00Z"  # same day, nothing changed: no write
    assert repo.upsert_postings([posting("gh:a:1")], "r2") == (1, 0)
    assert last_seen() == "2026-11-29T08:00:00Z"
    # same day, title changed: written
    repo.upsert_postings([{**posting("gh:a:1"), "title": "Senior Engineer"}], "r3")
    assert last_seen() == "2026-11-29T20:00:00Z"
    clock[0] = "2026-11-30T07:00:00Z"  # next day: touched again
    repo.upsert_postings([{**posting("gh:a:1"), "title": "Senior Engineer"}], "r4")
    assert last_seen() == "2026-11-30T07:00:00Z"


def test_sync_curated_adds_and_removes(jobs_repo: JobsRepo):
    jobs_repo.sync_curated({"greenhouse": ["Acme", "beta"], "lever": ["gamma"]})
    assert len(jobs_repo.active_boards()) == 3
    jobs_repo.sync_curated({"greenhouse": ["acme"]})  # case-insensitive identity
    boards = jobs_repo.active_boards()
    assert [(b["ats"], b["token"]) for b in boards] == [("greenhouse", "acme")]


def test_candidates_are_verified_or_rejected(jobs_repo: JobsRepo):
    jobs_repo.start_run("r1")
    jobs_repo.record_round(
        "r1",
        1,
        [
            result("lever:newco", "ok", "candidate", seen=3, found_in="remotive:1"),
            result("lever:ghost", "not_found", "candidate"),
            result("lever:flaky", "error", "candidate"),
        ],
    )
    overview = {b["token"]: b for b in jobs_repo.boards_overview()}
    assert overview["newco"]["status"] == "active" and overview["newco"]["origin"] == "discovered"
    assert overview["ghost"]["status"] == "rejected"
    assert "flaky" not in overview  # an error is retried next run, not rejected
    known = jobs_repo.known_board_keys(reject_retry_days=30)
    assert ("lever", "newco") in known and ("lever", "ghost") in known
    assert ("lever", "ghost") not in jobs_repo.known_board_keys(reject_retry_days=-1)


def test_fail_streak_and_retirement_of_discovered_boards(jobs_repo: JobsRepo):
    jobs_repo.start_run("r0")
    jobs_repo.record_round("r0", 1, [result("ashby:gone", "ok", "candidate", seen=1)])
    jobs_repo.sync_curated({"ashby": ["kept"]})
    for i in range(RETIRE_AFTER_NOT_FOUND):
        jobs_repo.start_run(f"r{i + 1}")
        jobs_repo.record_round(
            f"r{i + 1}",
            0,
            [
                result("ashby:gone", "not_found", "discovered"),
                result("ashby:kept", "not_found", "curated"),
            ],
        )
    overview = {b["token"]: b for b in jobs_repo.boards_overview()}
    assert overview["gone"]["status"] == "rejected"  # discovered: retired
    assert overview["kept"]["status"] == "active"  # curated: you decide
    assert overview["kept"]["fail_streak"] == RETIRE_AFTER_NOT_FOUND
    jobs_repo.start_run("r9")
    jobs_repo.record_round("r9", 0, [result("ashby:kept", "ok", "curated", seen=2)])
    assert {b["token"]: b for b in jobs_repo.boards_overview()}["kept"]["fail_streak"] == 0
