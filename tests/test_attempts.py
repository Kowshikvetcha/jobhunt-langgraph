"""The fail-closed submit protocol (ADR-030), without a browser: the attempts
table, emailed security codes, and the refill comparison."""

from __future__ import annotations

import base64
import sqlite3

import pytest

from jobhunt.apply.submit import compare_readback
from jobhunt.core.attempts import (
    AttemptBlocked,
    AttemptStore,
    normalize_company,
    normalize_title,
)
from jobhunt.core.db import open_domain_db
from jobhunt.core.gmail import mentions_company, message_text, otp_from_message


@pytest.fixture
def store(tmp_path) -> AttemptStore:
    conn = open_domain_db(tmp_path / "jobhunt.db")
    now = "2026-11-30T00:00:00Z"
    for jid, company, title in (("gh:acme:1", "Acme Inc.", "Data Engineer (R123)"),
                                ("lever:acme:9", "ACME", "Data Engineer"),
                                ("gh:other:2", "Other", "Data Engineer")):  # fmt: skip
        conn.execute(
            "INSERT INTO jobs (id, source, external_id, title, company, first_seen, last_seen, "
            "first_run_id) VALUES (?, 's', ?, ?, ?, ?, ?, 'r')",
            (jid, jid, title, company, now, now),
        )
    for i, jid in enumerate(("gh:acme:1", "lever:acme:9", "gh:other:2"), 1):
        conn.execute(
            "INSERT INTO applications (id, job_id, attempt, thread_id, mode, stage, "
            "graph_version, created_at, updated_at) VALUES (?, ?, 1, ?, 'live', 'running', "
            "'v', ?, ?)",
            (i, jid, f"job:{jid}:1", now, now),
        )
    conn.commit()
    return AttemptStore(conn)


def test_one_blocking_attempt_per_job(store):
    a = store.claim(1, "gh:acme:1", "hash")
    assert a["status"] == "started"
    with pytest.raises(AttemptBlocked) as blocked:
        store.claim(1, "gh:acme:1", "hash")
    assert blocked.value.existing["id"] == a["id"]
    store.finish(a["id"], "not_sent", detail="refused before the click")
    assert store.claim(1, "gh:acme:1", "hash")["status"] == "started"  # not_sent never blocks


def test_a_clicked_attempt_is_never_not_sent_by_code(store):
    a = store.claim(1, "gh:acme:1", "h")
    store.mark_clicked(a["id"])
    with pytest.raises(ValueError):
        store.finish(a["id"], "not_sent")  # after the click only you may say that
    store.finish(a["id"], "submit_unconfirmed", detail="no confirmation seen")
    assert [b["id"] for b in store.open_blockers()] == [a["id"]]
    store.resolve(a["id"], "not_sent", "no email, not in the portal")
    assert store.get(a["id"])["status"] == "not_sent" and store.open_blockers() == []
    with pytest.raises(ValueError):
        store.resolve(a["id"], "confirmed")  # only clicked, unconfirmed attempts resolve


def test_a_naukri_drawer_closed_before_its_save_is_withdrawn_with_evidence(store):
    a = store.claim(1, "gh:acme:1", "h")
    with pytest.raises(ValueError):
        store.withdrawn(a["id"], "page offers Apply again")  # no click recorded yet
    store.mark_clicked(a["id"])
    with pytest.raises(ValueError):
        store.withdrawn(a["id"], " ")  # never without the page's evidence
    store.withdrawn(a["id"], "closed before its Save; the job page offers Apply again")
    got = store.get(a["id"])
    assert got["status"] == "not_sent" and got["detail"].startswith("withdrawn before the last")
    assert store.open_blockers() == []
    store.claim(1, "gh:acme:1", "h2")  # not_sent does not block: the job can be tried again
    b = store.claim(2, "lever:acme:9", "h")
    store.mark_clicked(b["id"])
    store.finish(b["id"], "submit_unconfirmed")
    with pytest.raises(ValueError):
        store.withdrawn(b["id"], "evidence")  # an unconfirmed click is yours to settle


def test_confirmed_blocks_forever(store):
    a = store.claim(1, "gh:acme:1", "h")
    store.mark_clicked(a["id"])
    store.finish(a["id"], "confirmed", confirmation_url="https://x/confirmation")
    with pytest.raises(AttemptBlocked):
        store.claim(1, "gh:acme:1", "h")
    # the same posting under another id: found by company + title
    dup = store.already_applied("lever:acme:9", "ACME", "Data Engineer")
    assert dup is not None and dup["job_id"] == "gh:acme:1"
    assert store.already_applied("gh:other:2", "Other", "Data Engineer") is None


def test_the_unique_index_is_sqlites_not_ours(store):
    store.claim(1, "gh:acme:1", "h")
    with pytest.raises(sqlite3.IntegrityError):  # even raw SQL cannot add a second one
        store._conn.execute(
            "INSERT INTO attempts (application_id, job_id, status, packet_hash, started_at) "
            "VALUES (1, 'gh:acme:1', 'submit_clicked', 'h', 'x')"
        )


def test_stale_started_attempts_expire(store):
    a = store.claim(1, "gh:acme:1", "h")
    store._conn.execute("UPDATE attempts SET started_at = '2020-01-01T00:00:00Z' WHERE id = ?",
                        (a["id"],))  # fmt: skip
    store._conn.commit()
    assert store.expire_stale("gh:acme:1", minutes=30) == 1
    assert store.get(a["id"])["status"] == "not_sent"
    clicked = store.claim(1, "gh:acme:1", "h")
    store.mark_clicked(clicked["id"])
    store._conn.execute("UPDATE attempts SET started_at = '2020-01-01T00:00:00Z'")
    store._conn.commit()
    assert store.expire_stale("gh:acme:1", minutes=30) == 0  # a click never expires


def test_used_codes_are_remembered(store):
    a = store.claim(1, "gh:acme:1", "h")
    store.record_otp("AB12CD34", a["id"])
    store.record_otp("AB12CD34", a["id"])  # idempotent
    assert store.otp_used() == {"AB12CD34"}


def test_names_normalise():
    assert normalize_company("Acme, Inc.") == normalize_company("ACME") == "acme"
    assert normalize_company("Example Technologies Pvt Ltd") == "example"
    assert normalize_title("Senior Data Scientist (R14369)") == "senior data scientist"


# --------------------------------------------------------------------------
# security codes
# --------------------------------------------------------------------------
MAIL = "Hi Jane, thanks for applying to Acme. Your security code is: AB12CD34. Ref ZZ99YY88."


def test_codes_are_anchored_and_company_checked():
    # every candidate in the window, in order: the reader uses the first unused one
    assert otp_from_message(MAIL, "Acme Inc") == ["AB12CD34", "ZZ99YY88"]
    assert otp_from_message(MAIL, "Other Corp") == []  # another employer's code
    assert otp_from_message("Your code: AB12CD34", "") == []  # no "security code" anchor
    assert otp_from_message("security code ABCDEFGH", "") == []  # no digit
    far = "security code" + " filler" * 20 + " AB12CD34"
    assert otp_from_message(far, "") == []  # beyond the 80-character window
    assert mentions_company("Welcome to ACME!", "Acme Inc.")


def test_mail_text_prefers_plain_and_drops_styles():
    def part(mime: str, text: str) -> dict:
        return {
            "mimeType": mime,
            "body": {"data": base64.urlsafe_b64encode(text.encode()).decode()},
        }

    html = ("<html><head><style>.c{color:#A1B2C3D4}</style></head>"
            "<body>Your security code is 9X8Y7Z6W</body></html>")  # fmt: skip
    only_html = {"mimeType": "multipart/alternative", "parts": [part("text/html", html)]}
    assert "A1B2C3D4" not in message_text(only_html) and "9X8Y7Z6W" in message_text(only_html)
    both = {"parts": [part("text/plain", "plain code AB12CD34"), part("text/html", html)]}
    assert message_text(both) == "plain code AB12CD34"


# --------------------------------------------------------------------------
# the refill must read back what you approved
# --------------------------------------------------------------------------
def test_compare_readback():
    approved = [{"label": "Email", "wanted": "a@x", "got": "a@x", "ok": True},
                {"label": "Gender", "wanted": "Decline", "got": "", "ok": False}]  # fmt: skip
    same = {"problems": [], "fields": [{"label": "Email", "got": "a@x", "ok": True},
                                       {"label": "Gender", "got": "", "ok": False}]}  # fmt: skip
    assert compare_readback(approved, same) == []
    changed = {"problems": ["School: required, but not in the approved answers"],
               "fields": [{"label": "Email", "got": "b@x", "ok": True}]}  # fmt: skip
    diffs = compare_readback(approved, changed)
    assert diffs[0].startswith("School") and "now holds 'b@x'" in diffs[1]
    assert "Gender: no longer filled" in diffs
