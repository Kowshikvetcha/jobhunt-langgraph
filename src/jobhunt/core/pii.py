"""Private values (name, email, phone, salary...) that must never leave the machine
in a commit or a trace.

Source of truth: data/private_values.txt (gitignored), one literal per line.
Used by scripts/pii_guard.py (pre-commit) and core/tracing.py (LangSmith masking).
See docs/decisions/ADR-006-personal-data.md.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

MIN_LEN = 4

# Generic e-mail pattern; example/test domains are allowed in public files.
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org", "example.net")


def load_private_values(path: Path) -> list[str]:
    if not path.exists():
        return []
    values: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and len(line) >= MIN_LEN:
            values.append(line)
    # Longest first, so "Jane Q. Example" is masked before "Jane".
    return sorted(set(values), key=len, reverse=True)


def literal_patterns(values: Iterable[str]) -> list[re.Pattern[str]]:
    """Case-insensitive patterns; for phone-like values, tolerate spaces/dashes between digits."""
    patterns = []
    for value in values:
        digits = re.sub(r"\D", "", value)
        if len(digits) >= 7 and len(digits) >= len(value.replace(" ", "")) - 3:
            # phone-ish: match the digit sequence with optional separators
            body = r"[\s\-().]*".join(re.escape(d) for d in digits)
            patterns.append(re.compile(body))
        else:
            patterns.append(re.compile(re.escape(value), re.IGNORECASE))
    return patterns


def find_private(text: str, patterns: list[re.Pattern[str]]) -> list[tuple[int, int]]:
    """Return (pattern_index, line_number) for every hit. Never returns the value itself."""
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for idx, pat in enumerate(patterns):
            if pat.search(line):
                hits.append((idx, lineno))
    return hits


def foreign_emails(text: str) -> list[int]:
    """Line numbers containing an e-mail address outside the allowed example domains."""
    lines = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for match in EMAIL_RE.finditer(line):
            domain = match.group(0).rsplit("@", 1)[1].lower()
            if not domain.endswith(ALLOWED_EMAIL_DOMAINS):
                lines.append(lineno)
                break
    return lines


def mask(text: str, patterns: list[re.Pattern[str]], token: str = "<private>") -> str:
    for pat in patterns:
        text = pat.sub(token, text)
    return EMAIL_RE.sub("<email>", text)
