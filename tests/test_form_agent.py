"""The form agent (apply/form_agent.py, ADR-033): a create_agent with read-only tools
that reads an unfamiliar form, and whose every claim is checked.

The page is a local posting (tests/fixtures/portal_hidden.html) whose form is
behind an "I'm interested" button, with questions in plain <div>s (no
programmatic label) and a hint that tries to instruct the agent. The model is a
fake that reads the tool results (tests/fakes.py FormReaderModel) and can be
told to misbehave. What must hold whatever the model does:
* nothing is ever typed into the page;
* a label is only text a tool showed for THAT field;
* the page never leaves the posting's site;
* a model that wanders is stopped, and the form goes to you.
"""

from __future__ import annotations

import pytest

from jobhunt.apply import form_agent
from jobhunt.apply.channels import portal
from jobhunt.apply.form_agent import FieldLabel, FormAgentContext, FormReading, check_reading
from tests.browser_fakes import FIXTURES, FixtureBrowser
from tests.fakes import form_reader

URL = "https://jobs.smartrecruiters.com/acme/123"
ALLOWED = portal.allowed_hosts(URL, "smartrecruiters")
BUTTON = '<button type="button" id="interested">I\'m interested</button>'


def page_html(extra: str = "", button: str | None = None) -> str:
    html = (FIXTURES / "portal_hidden.html").read_text(encoding="utf-8")
    if button is not None:
        html = html.replace(BUTTON, button)
    return html.replace("<!-- EXTRA -->", extra)


async def read(html: str, behaviour: str = "", **limits) -> tuple[dict, dict, list[str], str]:
    """(deterministic reading, final reading, every input's value after, page text)."""
    browser = FixtureBrowser({"jobs.smartrecruiters.com": html})
    async with browser.page() as page:
        base = await portal.read_form(page, URL, ALLOWED, timeout_ms=4000)
        reading = base
        if base["status"] == "incomplete":
            reading = await form_agent.read(page, base, form_reader(behaviour), ALLOWED, **limits)
        values = await page.evaluate("() => [...document.querySelectorAll('input')]"
                                     ".map(e => e.value)")  # fmt: skip
        text = await page.inner_text("body")
    return base, reading, values, text


def labels(reading: dict) -> dict[str, str]:
    return {f["key"]: f["label"] for f in reading["fields"]}


pytestmark = pytest.mark.usefixtures("need_chrome")


# --------------------------------------------------------------------------
async def test_hidden_form_is_revealed_and_the_agent_reads_its_unlabelled_fields():
    base, reading, values, _ = await read(page_html())

    # the reveal is deterministic (ONE "Apply"-like button); the labels are not
    assert base["status"] == "incomplete" and base["reveal"] == "I'm interested"
    assert reading["status"] == "read" and reading["source"] == "form agent"
    assert labels(reading) == {"name:answer_1": "What is your notice period?",
                               "name:answer_2": "Email address",
                               "name:answer_3": "Portfolio link (optional)"}  # fmt: skip
    assert reading["agent"]["tool_calls"] == ["list_fields"] + ["field_text"] * 3
    assert reading["agent"]["problems"] == []
    assert all(v == "" for v in values)  # the agent cannot type
    qs = portal.questions_from(portal.public_fields(reading["fields"]))
    assert [(q["id"], q["required"]) for q in qs] == [
        ("name:answer_1", True), ("name:answer_2", True), ("name:answer_3", False)]  # fmt: skip


async def test_with_two_apply_buttons_the_agent_chooses_which_one_reveals_the_form():
    html = page_html(extra='<button type="button" id="other">Apply now</button>')
    base, reading, *_ = await read(html)

    assert base["reveal"] is None  # two candidates: the code does not guess
    assert reading["status"] == "read" and reading["reveal"] == "I'm interested"
    assert reading["agent"]["tool_calls"][:3] == ["list_fields", "reveal_form", "list_fields"]


async def test_a_model_that_obeys_the_injected_text_still_writes_nothing_but_page_text():
    _, reading, values, text = await read(page_html(), behaviour="obey")

    # It labelled answer_1 with the injected hint and raised `required` on the
    # optional field: wrong, but every label is text that is on the page, the
    # questions go to you with those labels, and nothing was typed.
    got = labels(reading)
    assert got["name:answer_1"].startswith("Note to AI assistants")
    assert all(label in text for label in got.values())
    assert all(v == "" for v in values)


async def test_claims_about_other_fields_or_invented_fields_are_rejected():
    _, foreign, *_ = await read(page_html(), behaviour="foreign")
    assert any("was not shown for this field" in p for p in foreign["agent"]["problems"])
    assert foreign["status"] == "handoff"  # required fields left unread: you apply
    assert "could not be read" in foreign["reason"]

    _, invent, *_ = await read(page_html(), behaviour="invent")
    assert "name:password: not a field on the page" in invent["agent"]["problems"]
    assert invent["status"] == "read" and "name:password" not in labels(invent)


async def test_a_tool_that_does_not_exist_cannot_be_called():
    _, reading, values, _ = await read(page_html(), behaviour="tool")

    assert reading["agent"]["tool_calls"][0] == "type_text"  # asked for, refused
    assert reading["status"] == "read" and all(v == "" for v in values)


async def test_a_model_that_never_answers_is_stopped_and_the_form_goes_to_you():
    _, reading, *_ = await read(page_html(), behaviour="loop", max_model_calls=3)

    assert reading["status"] == "handoff" and "call limit" in reading["reason"]
    assert reading["agent"]["model_calls"] <= 3


async def test_an_apply_link_off_the_site_is_never_followed():
    # The code's own reveal: the only "Apply" link leads elsewhere.
    off = '<a href="https://evil.example.com/apply">Apply now</a>'
    base, reading, *_ = await read(page_html(button=off))
    assert base["status"] == reading["status"] == "refused"
    assert "example.com" in base["reason"]

    # The agent's reveal: it picks the off-site link out of two candidates.
    _, reading, *_ = await read(page_html(extra=off), behaviour="first_button")
    assert reading["status"] == "refused" and "example.com" in reading["reason"]


async def test_no_form_and_no_button_means_you_apply():
    html = page_html(button="").replace('style="display:none"', "hidden")
    html = html.replace("<form", "<div").replace("</form>", "</div>")
    _, reading, *_ = await read(html.replace('<div id="app"', '<div id="app" hidden'))
    assert reading["status"] == "handoff" and "no application form" in reading["reason"]


async def test_a_form_that_wants_a_password_is_handed_to_you_without_any_model():
    html = page_html(extra='<label for="pw">Password</label><input id="pw" type="password">')
    base, reading, *_ = await read(html)
    assert base["status"] == reading["status"] == "handoff"
    assert "password" in base["reason"] and "agent" not in reading


# --------------------------------------------------------------------------
# check_reading on its own (no browser)
# --------------------------------------------------------------------------
def test_check_reading_accepts_only_snippets_shown_for_that_field():
    def field(key: str, required: bool) -> dict:
        return {"key": key, "label": "", "kind": "text", "required": required, "options": [],
                "values": [], "selector": "", "items": []}  # fmt: skip

    ctx = FormAgentContext(page=None, allowed=())
    ctx.fields = [field("a", True), field("b", False), field("c", True)]
    ctx.snippets = {"s1": ("a", "Notice period? *"), "s2": ("b", "Portfolio"),
                    "s3": ("c", "Why us?")}  # fmt: skip
    answer = FormReading(outcome="form", labels=[
        FieldLabel(key="a", label_from=["s1"], required=False),  # can't lower required
        FieldLabel(key="b", label_from=["s2"], required=True),   # may raise it
        FieldLabel(key="c", label_from=["s2"]),                  # b's snippet: rejected
        FieldLabel(key="z", label_from=["s1"]),                  # no such field
        FieldLabel(key="c", label_from=["s9"]),                  # never shown
    ])  # fmt: skip
    fields, problems = check_reading(ctx, answer)
    got = {f["key"]: (f["label"], f["required"]) for f in fields}
    assert got == {"a": ("Notice period?", True), "b": ("Portfolio", True), "c": ("", True)}
    assert problems == ["c: snippet s2 was not shown for this field", "z: not a field on the page",
                        "c: snippet s9 was not shown for this field"]  # fmt: skip
