"""Which questions does an application form ask?

* Greenhouse publishes each posting's form through its public API
  (`.../jobs/<id>?questions=true`): standard fields, custom screening questions,
  the city field (`location_questions`) and voluntary self-identification
  questions (`compliance` = US EEOC, `demographic_questions`).
* Other ATS forms are read from the page itself (M6c: the application graph's
  read_form node, apply/channels/portal.py); the answers subgraph receives that
  reading and never calls fetch_questions for them. Without a reading (no
  browser) they get the standard questions every form asks.
"""

from __future__ import annotations

from typing import Literal, NotRequired

from typing_extensions import TypedDict

from jobhunt.core.http import HttpClient
from jobhunt.discover.sources.base import BoardNotFound, get_json

# "location": Greenhouse's geocoded city field (filled by clicking a suggestion)
# "date": a date field read from the page (answers: answers/dates.py)
Kind = Literal["text", "textarea", "select", "multiselect", "file", "location", "date"]


class Question(TypedDict):
    id: str  # the form's field name, e.g. "first_name", "question_71128596"
    label: str
    required: bool
    kind: Kind
    options: list[str]  # select / multiselect choices ([] otherwise)
    section: Literal["standard", "custom", "eeo"]
    decline_option: NotRequired[str]  # EEO: the option that declines to answer


GH_TYPES: dict[str, Kind] = {
    "input_text": "text",
    "textarea": "textarea",
    "multi_value_single_select": "select",
    "multi_value_multi_select": "multiselect",
    "input_file": "file",
}
STANDARD_IDS = {"first_name", "last_name", "preferred_name", "email", "phone", "resume",
                "cover_letter"}  # fmt: skip
QUESTIONS_TTL = 6 * 3600


def parse_greenhouse(data: dict) -> list[Question]:
    out: list[Question] = []
    for q in data.get("questions") or []:
        # A question may offer alternatives (a file OR pasted text): use the first usable one.
        field = next((f for f in q.get("fields") or [] if f.get("type") in GH_TYPES), None)
        if not field:
            continue  # hidden fields
        kind = GH_TYPES[field["type"]]
        out.append(
            Question(
                id=str(field["name"]),
                label=(q.get("label") or "").strip(),
                required=bool(q.get("required")),
                kind=kind,
                options=[str(v.get("label") or "") for v in field.get("values") or []],
                section="standard" if field["name"] in STANDARD_IDS else "custom",
            )
        )
    # The city field lives outside `questions` (with hidden latitude/longitude).
    for q in data.get("location_questions") or []:
        for f in q.get("fields") or []:
            if f.get("name") == "location" and f.get("type") != "input_hidden":
                out.append(Question(id="location", label=(q.get("label") or "Location").strip(),
                                    required=bool(q.get("required")), kind="location",
                                    options=[], section="standard"))  # fmt: skip
    # US EEOC block: voluntary self-identification selects (#gender, #veteran_status...).
    for block in data.get("compliance") or []:
        for q in (block or {}).get("questions") or []:
            for f in q.get("fields") or []:
                if f.get("type") not in ("multi_value_single_select", "multi_value_multi_select"):
                    continue
                options = [str(v.get("label") or "") for v in f.get("values") or []]
                out.append(Question(
                    id=str(f["name"]), label=(q.get("label") or f["name"]).strip(),
                    required=bool(q.get("required")),
                    kind="multiselect" if f["type"] == "multi_value_multi_select" else "select",
                    options=options, section="eeo",
                ))  # fmt: skip
    demo = data.get("demographic_questions")
    blocks = demo if isinstance(demo, list) else [demo] if isinstance(demo, dict) else []
    for block in blocks:
        for q in (block or {}).get("questions") or []:
            options = q.get("answer_options") or []
            decline = next((o["label"] for o in options if o.get("decline_to_answer")), "")
            question = Question(
                id=f"demographic_{q.get('id')}",
                label=(q.get("label") or "").strip(),
                required=bool(q.get("required")),
                kind="multiselect" if q.get("type") == "multi_value_multi_select" else "select",
                options=[str(o.get("label") or "") for o in options],
                section="eeo",
            )
            if decline:
                question["decline_option"] = decline
            out.append(question)
    return out


def standard_questions() -> list[Question]:
    def q(qid: str, label: str, kind: Kind = "text", required: bool = True) -> Question:
        return Question(id=qid, label=label, required=required, kind=kind, options=[],
                        section="standard")  # fmt: skip

    return [
        q("first_name", "First Name"),
        q("last_name", "Last Name"),
        q("email", "Email"),
        q("phone", "Phone"),
        q("resume", "Resume/CV", "file"),
        q("linkedin", "LinkedIn Profile", required=False),
    ]


async def fetch_questions(http: HttpClient, job: dict) -> tuple[list[Question], str]:
    """(questions, where they came from)."""
    if job.get("ats") == "greenhouse" and job.get("board_token") and job.get("ats_job_id"):
        url = (
            f"https://boards-api.greenhouse.io/v1/boards/{job['board_token']}/jobs/"
            f"{job['ats_job_id']}?questions=true"
        )
        try:
            data = await get_json(http, url, ttl=QUESTIONS_TTL)
            return parse_greenhouse(data), "greenhouse form"
        except BoardNotFound:
            return standard_questions(), "posting gone: standard questions"
    return standard_questions(), "standard questions (this form is read in M6)"
