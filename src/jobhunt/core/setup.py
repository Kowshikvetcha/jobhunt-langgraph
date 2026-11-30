"""First-time setup for a fresh clone: `jobhunt init`.

Creates the gitignored folders and starter files the project expects. It never
overwrites an existing file, so it is safe to run again at any time.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class InitReport:
    created: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)


def _private_values_template(example: Path) -> str:
    """The example file's comments and blank lines (its sections and fill-in
    guide); any uncommented value line is dropped, so nothing needs deleting."""
    text = example.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if not line.strip() or line.startswith("#")]
    return "\n".join(lines) + "\n"


def init_project(root: Path) -> InitReport:
    report = InitReport()

    def rel(p: Path) -> str:
        return p.relative_to(root).as_posix()

    # Folders: data/ = your personal inputs, state/ = databases and artifacts.
    for folder in (root / "data", root / "state"):
        if folder.is_dir():
            report.kept.append(rel(folder) + "/")
        else:
            folder.mkdir(parents=True)
            report.created.append(rel(folder) + "/")

    # .env from the template (provider keys, tracing switch).
    env, env_example = root / ".env", root / ".env.example"
    if env.exists():
        report.kept.append(".env")
    elif env_example.exists():
        shutil.copyfile(env_example, env)
        report.created.append(".env")

    # data/private_values.txt: read by the pre-commit guard and the trace anonymizer.
    values = root / "data" / "private_values.txt"
    example = root / "samples" / "private_values.example.txt"
    if values.exists():
        report.kept.append(rel(values))
    elif example.exists():
        values.write_text(_private_values_template(example), encoding="utf-8")
        report.created.append(rel(values))

    # data/boards.json: the ATS job boards the discover graph sweeps (M1).
    boards = root / "data" / "boards.json"
    boards_example = root / "samples" / "boards.example.json"
    if boards.exists():
        report.kept.append(rel(boards))
    elif boards_example.exists():
        shutil.copyfile(boards_example, boards)
        report.created.append(rel(boards))

    # data/profile.md: the facts the triage LLM judges fit against (M2).
    profile = root / "data" / "profile.md"
    profile_example = root / "samples" / "profile.example.md"
    if profile.exists():
        report.kept.append(rel(profile))
    elif profile_example.exists():
        shutil.copyfile(profile_example, profile)
        report.created.append(rel(profile))

    # data/facts.toml: confirmed facts that answer form questions (M4).
    # data/resume_source.md + data/projects.json: what the tailor works from (M5).
    for name, example_name in (
        ("facts.toml", "facts.example.toml"),
        ("resume_source.md", "resume.example.md"),
        ("projects.json", "projects.example.json"),
    ):
        target, example_file = root / "data" / name, root / "samples" / example_name
        if target.exists():
            report.kept.append(rel(target))
        elif example_file.exists():
            shutil.copyfile(example_file, target)
            report.created.append(rel(target))

    return report
