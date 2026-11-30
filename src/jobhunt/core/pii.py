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


NATIONAL_DIGITS = 10
# Between two digits of a number: up to 3 non-letter, non-digit characters, so
# "98765 43210", "(987) 654-3210", "18,00,000", "1,800,000" and "31/01/1990"
# all match the same digit sequence.
DIGIT_GAP = r"[^\w\n]{0,3}"


def literal_patterns(values: Iterable[str]) -> list[re.Pattern[str]]:
    """Case-insensitive patterns; numbers match whatever separators are used.

    Invariant (tested): every value's pattern matches the value itself.
    """
    patterns = []
    for value in values:
        digits = re.sub(r"\D", "", value)
        if len(digits) >= 7 and len(digits) >= len(value.replace(" ", "")) - 3:
            # number-like (phone, salary, date): match the digit sequence with
            # any separators. A phone listed with its country code ("+91 ...",
            # 12 digits) is often written without it, so match on the last 10
            # digits: that catches both spellings (and a leading trunk "0").
            if len(digits) > NATIONAL_DIGITS:
                digits = digits[-NATIONAL_DIGITS:]
            pattern = re.compile(DIGIT_GAP.join(re.escape(d) for d in digits))
            if not pattern.search(value):  # e.g. letters between the digits
                pattern = re.compile(f"{pattern.pattern}|{re.escape(value)}", re.IGNORECASE)
            patterns.append(pattern)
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


PLACEHOLDER_RE = re.compile(r"\[private-\d+\]")


class Masker:
    """Reversible masking for text an LLM rewrites (M5 tailoring).

    Each distinct private value becomes a numbered placeholder ("[private-1]")
    before the text leaves the machine; `unmask` puts the values back into the
    model's output. One Masker is used for every piece of one résumé, so the
    same value always gets the same placeholder, and a check can tell whether
    a rewritten line uses a placeholder its source line did not have.
    """

    def __init__(self, patterns: list[re.Pattern[str]]) -> None:
        self._patterns = [*patterns, EMAIL_RE]
        self._by_value: dict[str, str] = {}
        self.values: dict[str, str] = {}  # placeholder -> original text

    def _placeholder(self, match: re.Match[str]) -> str:
        key = match.group(0).lower()
        if key not in self._by_value:
            ph = f"[private-{len(self._by_value) + 1}]"
            self._by_value[key] = ph
            self.values[ph] = match.group(0)
        return self._by_value[key]

    def mask(self, text: str) -> str:
        for pat in self._patterns:
            text = pat.sub(self._placeholder, text)
        return text

    def unmask(self, text: str) -> str:
        return PLACEHOLDER_RE.sub(lambda m: self.values.get(m.group(0), m.group(0)), text)
