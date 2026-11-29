"""Live: the triage LLM stage against the labelled sample set. About $0.02.

Run:  uv run pytest -m live tests/test_live_triage_eval.py -s
"""

from __future__ import annotations

import pytest

from jobhunt.core.services import build_services
from jobhunt.triage.evaluation import evaluate, load_cases, sample_profile

pytestmark = pytest.mark.live


async def test_llm_stage_matches_labels():
    services = build_services()
    samples = services.settings.paths.samples
    rows = await evaluate(
        services,
        load_cases(samples / "triage_eval.jsonl"),
        sample_profile(samples / "profile.example.md"),
    )
    for r in rows:
        mark = "ok " if r.correct else "BAD"
        print(f"{mark} {r.id} {r.title:<36} label={r.label:<9} got={r.verdict:<9} "
              f"fit={r.score:>3}{' (judged)' if r.judged else ''}")  # fmt: skip
    labelled = [r for r in rows if r.label != "either"]
    accuracy = sum(r.correct for r in labelled) / len(labelled)
    assert accuracy >= 0.75, f"only {accuracy:.0%} of labelled cases correct"
