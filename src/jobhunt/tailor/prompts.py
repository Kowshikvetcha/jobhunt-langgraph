"""Prompts and output schemas for the two LLM steps of tailoring.

    rewrite (role "smart")  -> Draft      every bullet CITES the master bullets it states
    check   (role "judge")  -> FactCheck  one verdict per summary/bullet

The citations are what make checking possible: code can verify that numbers,
tools and private values in a bullet appear in the bullets it cites
(tailor/checks.py), and the judge only has to compare each bullet with its own
sources, not with the whole résumé.

Both models see the MASKED master résumé (private values as "[private-N]")
and never the header (name, contact details).
"""

from __future__ import annotations

from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from jobhunt.tailor.select import has_term

PROMPT_VERSION = "tailor-v1"

RULES = """\
You tailor a candidate's résumé to one job. The MASTER RESUME is the only source
of facts. You may reorder, rephrase, shorten, merge two bullets of the same role,
and drop weak bullets. You may use the job's wording only where a master bullet
already says the same thing in other words.

Never add anything the cited master bullets do not state: no new tools or
technologies, numbers, employers, products, titles, dates, team sizes, outcomes
or responsibilities, and no stronger ownership or seniority ("led", "owned",
"architected", "designed" when the source says "built", "worked on",
"contributed to" or "helped").

Format:
- Work experience: for EVERY role, bullets in order of relevance to the job.
  Keep at least {min_bullets} bullets per role (or all of a role's bullets if it
  has fewer), never more than the role has in the master. At most {max_words}
  words per bullet. Each bullet lists in `sources` the ids of the master bullets
  of THE SAME ROLE that it states (e.g. ["r1.b2"] or ["r1.b2", "r1.b4"]).
- Summary: 2-3 sentences, first person implied (no "I"), built only from the
  master summary (id "s1"), bullets and skills (id "skills"); list those ids in
  `summary_sources`.
- Keep placeholders such as [private-1] exactly as written, and only where the
  cited sources have them.
"""


class DraftBullet(BaseModel):
    text: str = Field(description="The bullet: one sentence, or two short ones")
    sources: list[str] = Field(description="Ids of the master bullets it states, e.g. ['r1.b2']")


class DraftRole(BaseModel):
    role_id: str = Field(description="The master role id, e.g. 'r1'")
    bullets: list[DraftBullet]


class Draft(BaseModel):
    """A tailored summary and experience section, with citations."""

    summary: str
    summary_sources: list[str] = Field(
        description="Ids the summary draws on: 's1', bullet ids, 'skills'"
    )
    roles: list[DraftRole]
    notes: str = Field(description="One sentence: what you emphasised for this job, and why")


class ItemVerdict(BaseModel):
    id: str = Field(description="The item id exactly as given, e.g. 'summary' or 'r1.d2'")
    supported: bool = Field(description="True only if EVERY claim is stated by the item's sources")
    problem: str = Field("", description="What is not supported, quoting it; '' if supported")


class FactCheck(BaseModel):
    """A judge's verdict on every item of a draft."""

    verdicts: list[ItemVerdict]


# --------------------------------------------------------------------------
# Messages
# --------------------------------------------------------------------------
def master_block(master: dict[str, Any]) -> str:
    lines = [f"SUMMARY [s1]: {master['summary']['text'] or '(none)'}", ""]
    for role in master["roles"]:
        lines.append(f"ROLE {role['id']}: {role['heading']}")
        lines += [f"  [{b['id']}] {b['text']}" for b in role["bullets"]]
        lines.append("")
    lines.append(f"SKILLS [skills]: {', '.join(master['skills']) or '(none)'}")
    return "\n".join(lines)


def draft_block(draft: dict[str, Any]) -> str:
    lines = [f"SUMMARY: {draft['summary']['text']}  (sources: {draft['summary']['sources']})"]
    for role in draft["roles"]:
        lines.append(f"ROLE {role['role_id']}:")
        lines += [f"  [{b['id']}] {b['text']}  (sources: {b['sources']})" for b in role["bullets"]]
    return "\n".join(lines)


def rewrite_messages(
    *,
    master: dict[str, Any],
    job: dict[str, Any],
    jd: str,
    keywords: list[str],
    min_bullets: int,
    max_words: int,
    previous: dict[str, Any] | None = None,
    problems: list[dict[str, Any]] | None = None,
) -> list[BaseMessage]:
    have = [k for k in keywords if has_term(master["text"], k)]
    parts = [
        f"JOB: {job.get('title')} at {job.get('company')}",
        f"JOB DESCRIPTION (requirements first):\n{jd}",
        f"KEYWORDS THE JOB STRESSES: {', '.join(keywords) or '(none)'}",
        f"...OF WHICH THE MASTER RESUME ALREADY MENTIONS: {', '.join(have) or '(none)'}",
        f"MASTER RESUME:\n{master_block(master)}",
    ]
    if previous is not None:
        # LEARN: the OPTIMIZER half of evaluator-optimizer. The writer gets its
        # own previous draft back with the evaluator's findings, and fixes only
        # those (docs/learn/11-workflow-patterns.md).
        found = "\n".join(f"- {p['item']}: {p['message']}" for p in problems or [])
        parts += [
            f"YOUR PREVIOUS DRAFT:\n{draft_block(previous)}",
            "A CHECK FOUND THESE PROBLEMS. Return the whole draft again with every problem "
            f"fixed (use the master's own wording if in doubt) and the rest unchanged:\n{found}",
        ]
    return [
        SystemMessage(RULES.format(min_bullets=min_bullets, max_words=max_words)),
        HumanMessage("\n\n".join(parts)),
    ]


JUDGE_RULES = """\
You are a strict fact-checker for a tailored résumé. Each ITEM was rewritten
from the SOURCES listed under it. Decide, for every item, whether EVERY claim in
it is stated by its sources.

Not supported: a tool, technology, number, employer, product, title, date, team
size, outcome or responsibility the sources do not state; stronger ownership or
seniority than the sources ("led", "owned", "architected" for "built",
"worked on", "contributed"); a wider scope ("company-wide", "end-to-end",
"production" when the sources do not say so); two facts merged into a claim
neither source makes.

Supported: rewording with the same meaning, shortening, leaving things out,
reordering, and combining facts the cited sources state. Placeholders such as
[private-1] stand for real names; treat them as stated text.

Return one verdict per item id, in the order given. When unsure, it is NOT
supported.
"""


def check_messages(items: list[dict[str, Any]], sources: dict[str, str]) -> list[BaseMessage]:
    blocks = []
    for item in items:
        cited = "\n".join(
            f"    [{sid}] {sources.get(sid, '(unknown id)')}" for sid in item["sources"]
        )
        blocks.append(f"ITEM {item['id']}: {item['text']}\n  SOURCES:\n{cited or '    (none)'}")
    return [SystemMessage(JUDGE_RULES), HumanMessage("\n\n".join(blocks))]
