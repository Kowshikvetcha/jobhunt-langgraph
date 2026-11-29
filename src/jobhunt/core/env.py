"""Project-isolated environment variables.

This project uses ONLY its own `.env` for provider keys and tracing settings.
Variables with the same prefixes that were inherited from the system/user
environment are removed, so e.g. a machine-wide ANTHROPIC_BASE_URL or
OPENAI_API_KEY can never silently change which endpoint or account a run uses.

Why: LangChain provider SDKs read os.environ directly (OPENAI_API_KEY,
ANTHROPIC_BASE_URL, LANGSMITH_TRACING, ...). Isolating at startup is the only
way to make "what this project talks to" depend on this project alone.
See docs/decisions/ADR-004-own-environment.md.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

# Prefixes owned by this project. Anything inherited with these prefixes and not
# set in .env is dropped from os.environ.
ISOLATED_PREFIXES: tuple[str, ...] = (
    "OPENAI_",
    "AZURE_OPENAI_",
    "ANTHROPIC_",
    "GOOGLE_API_KEY",
    "GEMINI_",
    "OLLAMA_",
    "MISTRAL_",
    "GROQ_",
    "DEEPSEEK_",
    "XAI_",
    "TOGETHER_",
    "FIREWORKS_",
    "HUGGINGFACEHUB_",
    "LANGSMITH_",
    "LANGCHAIN_",
    "JOBHUNT_",
)


@dataclass
class EnvReport:
    """What activate_project_env() did — shown by `jobhunt doctor` (names only, never values)."""

    env_file: Path
    env_file_found: bool
    loaded: list[str] = field(default_factory=list)
    removed_inherited: list[str] = field(default_factory=list)


def activate_project_env(root: Path, *, environ: dict[str, str] | None = None) -> EnvReport:
    """Make os.environ reflect this project's `.env` for all ISOLATED_PREFIXES.

    `environ` is injectable for tests; defaults to the real os.environ.
    Keys like JOBHUNT_HOME that tests/launchers set explicitly are kept.
    """
    env = os.environ if environ is None else environ
    env_file = root / ".env"
    values = {k: v for k, v in dotenv_values(env_file).items() if v not in (None, "")}

    keep = {"JOBHUNT_HOME"}
    removed = [
        key
        for key in list(env)
        if key.startswith(ISOLATED_PREFIXES) and key not in values and key not in keep
    ]
    for key in removed:
        del env[key]
    for key, value in values.items():
        env[key] = value

    return EnvReport(
        env_file=env_file,
        env_file_found=env_file.exists(),
        loaded=sorted(values),
        removed_inherited=sorted(removed),
    )
