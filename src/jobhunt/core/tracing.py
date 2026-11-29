"""LangSmith tracing that always goes through an anonymizer.

LEARN: LangChain/LangGraph trace automatically when LANGSMITH_TRACING=true is in
the environment — but that path uses a default LangSmith client with no masking.
Instead we keep LANGSMITH_TRACING unset (core/env.py removes inherited copies)
and turn tracing on explicitly with `tracing_v2_enabled(client=...)`, passing a
`langsmith.Client(anonymizer=...)` that replaces private values in every run's
inputs/outputs before upload.
See docs/decisions/ADR-007-tracing.md (links to the LangSmith masking docs).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from jobhunt.core.pii import literal_patterns, load_private_values, mask
from jobhunt.core.settings import AppSettings


def build_anonymizer(values: list[str]):
    """A function LangSmith calls on every string node of a run's inputs/outputs."""
    from langsmith.anonymizer import create_anonymizer

    patterns = literal_patterns(values)

    def replace(text: str, _path: list[str | int]) -> str:
        return mask(text, patterns)

    return create_anonymizer(replace)


def make_client(settings: AppSettings):
    from langsmith import Client

    values = load_private_values(settings.paths.private_values)
    return Client(anonymizer=build_anonymizer(values))


@contextmanager
def traced(settings: AppSettings, *, tags: list[str] | None = None) -> Iterator[Any]:
    """Wrap a graph run: traces it to LangSmith (masked) if JOBHUNT_TRACING=true, else no-op."""
    if not settings.tracing_enabled:
        yield None
        return
    from langchain_core.tracers.context import tracing_v2_enabled

    with tracing_v2_enabled(
        project_name=settings.tracing.project, client=make_client(settings), tags=tags
    ) as tracer:
        yield tracer
