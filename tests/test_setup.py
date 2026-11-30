"""`jobhunt init` creates the gitignored folders and starter files, and never overwrites."""

from __future__ import annotations

import shutil
from pathlib import Path

from jobhunt.core.pii import load_private_values
from jobhunt.core.setup import init_project

REPO = Path(__file__).resolve().parents[1]


def fresh_clone(tmp_path: Path) -> Path:
    shutil.copytree(REPO / "samples", tmp_path / "samples")
    shutil.copyfile(REPO / ".env.example", tmp_path / ".env.example")
    return tmp_path


def test_init_creates_folders_and_starter_files(tmp_path: Path):
    root = fresh_clone(tmp_path)
    report = init_project(root)

    assert set(report.created) == {
        "data/",
        "state/",
        ".env",
        "data/private_values.txt",
        "data/boards.json",
        "data/profile.md",
        "data/facts.toml",
        "data/resume_source.md",
        "data/projects.json",
    }
    # the résumé template has the shape the tailor needs; the projects file loads
    from jobhunt.core.pii import Masker
    from jobhunt.tailor.resume import master_view
    from jobhunt.tailor.select import load_projects

    view = master_view((root / "data" / "resume_source.md").read_text(encoding="utf-8"), Masker([]))
    assert len(view["roles"]) == 2 and view["summary"]["text"]
    assert len(load_projects(root / "data" / "projects.json")["projects"]) == 2
    # the facts template parses into the Facts model
    from jobhunt.answers.facts import load_facts

    assert load_facts(root / "data" / "facts.toml").work.notice_days == "30"
    # the boards template is valid and every listed ATS is supported
    from jobhunt.discover.registry import load_boards_file

    assert sum(len(v) for v in load_boards_file(root / "data" / "boards.json").values()) > 0
    assert (root / ".env").read_text() == (root / ".env.example").read_text()
    # the template keeps the instructions and sections but ships no sample values
    values_file = root / "data" / "private_values.txt"
    assert load_private_values(values_file) == []
    assert "# ---- Phone numbers" in values_file.read_text(encoding="utf-8")


def test_init_never_overwrites(tmp_path: Path):
    root = fresh_clone(tmp_path)
    init_project(root)
    (root / ".env").write_text("OPENAI_API_KEY=mine\n")
    (root / "data" / "private_values.txt").write_text("my value here\n")

    report = init_project(root)

    assert report.created == []
    assert (root / ".env").read_text() == "OPENAI_API_KEY=mine\n"
    assert (root / "data" / "private_values.txt").read_text() == "my value here\n"
