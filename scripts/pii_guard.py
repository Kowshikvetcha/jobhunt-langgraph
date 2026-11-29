"""Pre-commit hook: refuse to commit personal data into this public repo.

Blocks a commit when a staged file:
  1. lives under data/ or state/, or is a .env file (except .env.example);
  2. contains any value listed in data/private_values.txt (case-insensitive;
     phone numbers match with or without spaces/dashes);
  3. contains an e-mail address outside example.com/.org/.net.

It never prints the matched value — only file, line and a hint.
Run manually:  uv run python scripts/pii_guard.py <files...>
See docs/decisions/ADR-006-personal-data.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from jobhunt.core.pii import (  # noqa: E402
    find_private,
    foreign_emails,
    literal_patterns,
    load_private_values,
)

BLOCKED_DIRS = ("data/", "state/")
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".ico", ".db", ".sqlite"}


def check(files: list[str], private_file: Path) -> list[str]:
    problems: list[str] = []
    values = load_private_values(private_file)
    patterns = literal_patterns(values)

    for name in files:
        rel = Path(name).as_posix()
        if rel.startswith(BLOCKED_DIRS) or (
            Path(rel).name.startswith(".env") and Path(rel).name != ".env.example"
        ):
            problems.append(f"{rel}: personal-data location must never be committed")
            continue
        path = ROOT / rel
        if not path.is_file() or path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for idx, lineno in find_private(text, patterns):
            hint = values[idx][:2] + "***"
            problems.append(f"{rel}:{lineno}: contains a private value ({hint})")
        for lineno in foreign_emails(text):
            problems.append(f"{rel}:{lineno}: contains a real-looking e-mail address")
    return problems


def main(argv: list[str]) -> int:
    private_file = ROOT / "data" / "private_values.txt"
    problems = check(argv, private_file)
    if not private_file.exists():
        print(
            "pii-guard: note: data/private_values.txt is missing; only path and e-mail checks ran"
        )
    if problems:
        print("pii-guard: BLOCKED — personal data in staged files:")
        for p in problems:
            print("  " + p)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
