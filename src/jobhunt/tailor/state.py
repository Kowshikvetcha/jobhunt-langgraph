"""State of the tailor subgraph.

LEARN: the application thread does not share keys with this graph. Its
`tailor` node CALLS this graph and maps state in both directions
(apply/nodes.py): {job_id, job} in, {tailored} out. Everything below lives
only inside one tailoring run — drafts, findings, the round counter — saved in
the application thread under the "tailor:<task id>" checkpoint namespace.

Only MASKED résumé text is ever in this state ("[private-N]" placeholders);
the real values are put back when the file is written (nodes.render).
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, NotRequired

from typing_extensions import TypedDict


class TailorInput(TypedDict):
    job_id: str
    job: dict[str, Any]  # title, company (for the prompt and the file name)


class TailorOutput(TypedDict):
    tailored: dict[str, Any]


class TailorState(TypedDict):
    job_id: str
    job: dict[str, Any]
    master: NotRequired[dict[str, Any]]  # masked master view (tailor/resume.py)
    keywords: NotRequired[list[str]]  # the job's top keywords, ranked
    vocabulary: NotRequired[list[str]]  # terms the checks watch for
    projects: NotRequired[list[dict[str, Any]]]
    stack_line: NotRequired[str | None]
    coverage_before: NotRequired[dict[str, Any]]
    fallback: NotRequired[str]  # why no LLM is used ("" = it is)
    # --- the evaluator-optimizer loop ---
    round: NotRequired[int]  # rewrites done so far
    max_rounds: NotRequired[int]  # the loop's bound, fixed when the run starts
    draft: NotRequired[dict[str, Any] | None]  # the latest draft, with citations
    problems: NotRequired[list[dict[str, str]]]  # findings on the latest draft
    stopped: NotRequired[str]  # why the loop ended early (budget, unreadable output)
    checks: Annotated[list[dict[str, Any]], operator.add]  # one line per check round
    # --- result ---
    final: NotRequired[dict[str, Any]]  # checked / repaired content, or the baseline
    tailored: NotRequired[dict[str, Any]]
