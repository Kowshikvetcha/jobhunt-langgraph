"""The candidate profile the fit assessment reads (data/profile.md).

Data minimisation before every LLM call (ADR-016): the model needs your skills
and experience to judge fit, not your name or contact details. So every value
in data/private_values.txt (name, e-mails, phones, salary figures, employer...)
and every e-mail address is replaced with "[redacted]" before the text leaves
this machine. The hash of the masked text goes into the LLM cache key: editing
your profile invalidates cached assessments; nothing else does.
"""

from __future__ import annotations

import functools
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from jobhunt.core.pii import literal_patterns, load_private_values, mask
from jobhunt.core.settings import AppSettings

MAX_PROFILE_CHARS = 12_000


class ProfileMissing(FileNotFoundError):
    pass


@dataclass(frozen=True)
class FitProfile:
    text: str  # masked
    hash: str


def _mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


def load_fit_profile(settings: AppSettings) -> FitProfile:
    path, values = settings.paths.profile, settings.paths.private_values
    if not path.exists():
        raise ProfileMissing(
            f"{path} not found: describe your experience and skills there "
            "(template: samples/profile.example.md), or run triage with --no-llm"
        )
    return _load(str(path), _mtime(path), str(values), _mtime(values))


@functools.lru_cache(maxsize=4)
def _load(path: str, _mtime1: float, values_path: str, _mtime2: float) -> FitProfile:
    raw = Path(path).read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", raw, flags=re.S)  # template instructions
    patterns = literal_patterns(load_private_values(Path(values_path)))
    text = mask(text, patterns, token="[redacted]")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()[:MAX_PROFILE_CHARS]
    return FitProfile(text=text, hash=hashlib.sha256(text.encode()).hexdigest()[:16])
