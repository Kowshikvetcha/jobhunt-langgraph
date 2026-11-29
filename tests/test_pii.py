"""The privacy guard: the pre-commit hook and the trace anonymizer."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from jobhunt.core.pii import foreign_emails, literal_patterns, load_private_values, mask
from jobhunt.core.tracing import build_anonymizer

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pii_guard", REPO / "scripts" / "pii_guard.py")
pii_guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pii_guard)

VALUES = ["Jane Q. Example", "jane.private@example.com", "+1 555 0100"]


def write_values(tmp_path: Path) -> Path:
    f = tmp_path / "private_values.txt"
    f.write_text("# comment\n" + "\n".join(VALUES) + "\nab\n", encoding="utf-8")
    return f


def test_load_ignores_comments_and_short_values(tmp_path: Path):
    assert set(load_private_values(write_values(tmp_path))) == set(VALUES)


def test_phone_matches_with_any_separators():
    pats = literal_patterns(["+1 555 0100"])
    assert pats[0].search("call 1-555-0100 now")
    assert pats[0].search("call (1) 5550100")


def test_mask_replaces_values_and_emails():
    text = "Jane Q. Example, JANE.PRIVATE@EXAMPLE.COM, phone 15550100, other a@example.org"
    out = mask(text, literal_patterns(VALUES))
    assert "Jane" not in out and "5550100" not in out and "a@example.org" not in out
    assert "<private>" in out and "<email>" in out


def test_foreign_emails_allows_example_domains():
    real = "you@" + "realmail.io"  # concatenated so this file passes the guard itself
    assert foreign_emails(f"me@example.com\n{real}") == [2]


def test_guard_blocks_private_value_and_never_prints_it(tmp_path, monkeypatch, capsys):
    values_file = write_values(tmp_path)
    staged = REPO / "tests" / "_tmp_staged.md"
    staged.write_text("hello\nwritten by Jane Q. Example\n", encoding="utf-8")
    try:
        problems = pii_guard.check(["tests/_tmp_staged.md"], values_file)
    finally:
        staged.unlink()
    assert problems == ["tests/_tmp_staged.md:2: contains a private value (Ja***)"]
    assert all("Example" not in p for p in problems)


def test_guard_blocks_personal_data_paths(tmp_path):
    problems = pii_guard.check(
        ["data/profile.md", ".env", ".env.example", "state/x.db"], tmp_path / "none.txt"
    )
    assert len(problems) == 3  # .env.example is allowed


def test_anonymizer_masks_nested_trace_payloads():
    anonymize = build_anonymizer(VALUES)
    payload = {"messages": [{"content": "Candidate Jane Q. Example, tel +1 555 0100"}], "n": 3}
    out = anonymize(payload)
    assert "Jane" not in str(out) and "0100" not in str(out)
    assert out["n"] == 3
