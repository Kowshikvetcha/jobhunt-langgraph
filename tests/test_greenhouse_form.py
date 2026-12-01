"""The Greenhouse form filler against a local copy of the form's DOM, in real headless Chrome.

What this pins down (docs/learn/12-browser-nodes.md, ADR-029):
* every kind of field is filled AND read back (text, textarea, react-select,
  the phone's country picker, late-loading city suggestions, checkboxes, the file)
* a value the page drops after filling is caught by the read-back
* a required field the plan does not cover is reported, never guessed
* an option that does not exist commits nothing
* voluntary self-identification failures are warnings, not problems
* a redirect off greenhouse.io is refused; a page without a form is reported
* the submit button is never pressed
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from jobhunt.apply.channels import greenhouse
from jobhunt.apply.channels.greenhouse import FieldPlan, fill_form, form_url
from tests.browser_fakes import FixtureBrowser, form_html

URL = form_url("acme", "123")
WHY = "The data platform work.\nAnd the team."
pytestmark = pytest.mark.usefixtures("need_chrome")


@pytest.fixture(autouse=True)
def no_upload_pause(monkeypatch):
    # the fixture has no server to upload to; a live form needs the pause
    monkeypatch.setattr(greenhouse, "UPLOAD_SETTLE_MS", 0)


def f(id_: str, label: str, kind: str, value, required: bool = True,
      voluntary: bool = False) -> FieldPlan:  # fmt: skip
    return FieldPlan(
        id=id_, label=label, kind=kind, value=value, required=required, voluntary=voluntary
    )  # type: ignore[typeddict-item]


@pytest.fixture
def resume(tmp_path: Path) -> Path:
    p = tmp_path / "Jane_Example_Acme.pdf"
    p.write_bytes(b"%PDF-1.4 test")
    return p


def full_plan(resume: Path) -> list[FieldPlan]:
    return [
        f("first_name", "First Name", "text", "Jane"),
        f("last_name", "Last Name", "text", "Example"),
        f("email", "Email", "text", "jane@example.com"),
        f("phone", "Phone", "phone", "98765 43210"),
        f("location", "Location (City)", "location", "Example City, Example State, Example Land"),
        f("resume", "Resume/CV", "file", str(resume)),
        f("question_1", "Do you need visa sponsorship?", "select", "No"),
        f("question_2", "What is your notice period?", "text", "30 days"),
        f("question_3", "Why do you want to join us?", "textarea", WHY),
        f("question_4", "Pronouns", "multiselect", ["They/Them"], required=False),
        f("gender", "Gender", "select", "Decline To Self Identify", required=False, voluntary=True),
    ]  # fmt: skip


async def run(browser: FixtureBrowser, plan: list[FieldPlan], tmp_path: Path, **kw) -> dict:
    async with browser.page() as page:
        return await fill_form(page, URL, plan, screenshot=tmp_path / "shots" / "form.png",
                               **{"country": "India", "calling_code": "91", **kw})  # fmt: skip


async def test_every_kind_of_field_is_filled_and_read_back(resume, tmp_path):
    browser = FixtureBrowser({"job-boards.greenhouse.io": form_html()})
    report = await run(browser, full_plan(resume), tmp_path)

    assert report["status"] == "filled", report["problems"]
    assert report["problems"] == report["warnings"] == report["unfilled"] == []
    got = {x["id"]: x for x in report["fields"]}
    assert all(x["ok"] for x in report["fields"])
    assert got["phone"]["got"] == "+91 98765 43210"  # the country select shows the calling code
    assert got["location"]["got"] == "Example City, Example State, Example Land"  # not "Heights"
    assert got["resume"]["got"] == "Jane_Example_Acme.pdf"
    assert got["question_4"]["got"] == "They/Them"
    assert (await asyncio.to_thread(Path(report["screenshot"]).stat)).st_size > 1000
    assert browser.submitted == [False]  # the submit button was never pressed


async def test_dropdowns_that_start_working_late_get_a_second_try(resume, tmp_path):
    # seen live: on one load every dropdown failed while the text boxes filled
    late = "<script>window.MENUS_LATE_MS = 1500;</script>"
    browser = FixtureBrowser({"job-boards.greenhouse.io": form_html(late)})
    report = await run(browser, full_plan(resume), tmp_path)

    assert report["status"] == "filled", report["problems"]
    assert all(x["ok"] for x in report["fields"])


async def test_a_value_the_page_drops_is_caught(resume, tmp_path):
    extra = '<label for="question_5">Portfolio URL</label><input id="question_5" data-clears>'
    browser = FixtureBrowser({"job-boards.greenhouse.io": form_html(extra)})
    plan = [*full_plan(resume), f("question_5", "Portfolio URL", "text", "https://example.com")]
    report = await run(browser, plan, tmp_path)

    assert report["status"] == "problems"
    bad = [x for x in report["fields"] if not x["ok"]]
    assert [x["id"] for x in bad] == ["question_5"] and bad[0]["got"] == ""
    assert report["problems"] == ["Portfolio URL: the form holds something else"]


async def test_a_required_field_outside_the_plan_is_reported(resume, tmp_path):
    extra = '<label for="school--0">School*</label><input id="school--0" aria-required="true">'
    browser = FixtureBrowser({"job-boards.greenhouse.io": form_html(extra)})
    report = await run(browser, full_plan(resume), tmp_path)

    assert report["status"] == "problems"
    assert report["unfilled"] == [{"id": "school--0", "label": "School*", "planned": False}]
    assert report["problems"] == ["School*: required, but not in the approved answers"]


async def test_an_option_that_does_not_exist_commits_nothing(resume, tmp_path):
    plan = [x if x["id"] != "question_1" else f("question_1", "Sponsorship", "select", "Maybe")
            for x in full_plan(resume)]  # fmt: skip
    report = await run(FixtureBrowser({"job-boards.greenhouse.io": form_html()}), plan, tmp_path)
    q1 = next(x for x in report["fields"] if x["id"] == "question_1")
    assert report["status"] == "problems" and not q1["ok"] and q1["got"] == ""
    assert report["problems"] == ["Sponsorship: could not be filled"]


async def test_voluntary_self_identification_is_only_a_warning(resume, tmp_path):
    plan = [x if x["id"] != "gender" else
            f("gender", "Gender", "select", "Prefer not", required=False, voluntary=True)
            for x in full_plan(resume)]  # fmt: skip
    report = await run(FixtureBrowser({"job-boards.greenhouse.io": form_html()}), plan, tmp_path)
    assert report["status"] == "filled" and report["problems"] == []
    assert report["warnings"] == ["Gender: could not be filled"]


async def test_the_phone_country_needs_a_fact(resume, tmp_path):
    report = await run(FixtureBrowser({"job-boards.greenhouse.io": form_html()}),
                       full_plan(resume), tmp_path, country="")  # fmt: skip
    assert report["status"] == "problems"
    assert any("identity.country" in p for p in report["problems"])


async def test_a_redirect_off_greenhouse_is_refused(tmp_path):
    away = "<script>location.href = 'https://careers.example.com/apply';</script>"
    browser = FixtureBrowser({"job-boards.greenhouse.io": away,
                              "careers.example.com": "<input id='first_name'>"})  # fmt: skip
    async with browser.page() as page:
        report = await fill_form(page, URL, [], screenshot=None)
        await page.wait_for_timeout(300)
        if report["status"] != "refused":  # the redirect may land after "load"
            report = await fill_form(page, URL, [], screenshot=None)
    assert report["status"] == "refused" and "greenhouse.io" in report["reason"]


async def test_a_page_without_a_form_is_reported(tmp_path):
    browser = FixtureBrowser({"job-boards.greenhouse.io": "<h1>This job is no longer open</h1>"})
    async with browser.page() as page:
        report = await fill_form(page, URL, [], screenshot=None, form_timeout_ms=1000)
    assert report["status"] == "problems" and "no application form" in report["problems"][0]


RACE_OPTIONS = '["Asian", "White", "Two or More Races", "Decline To Self Identify"]'
BEHIND_THE_GATE = (
    '<div class="select" data-id="hispanic_ethnicity" data-label="Are you Hispanic/Latino?" '
    'data-options=\'["Yes", "No", "Decline To Self Identify"]\'></div><div id="race-box"></div>'
    "<script>document.addEventListener('jh-commit', (e) => {"
    "  if (e.detail.id !== 'hispanic_ethnicity' || e.detail.label !== 'No') return;"
    "  const box = document.getElementById('race-box'); if (box.children.length) return;"
    "  const host = document.createElement('div'); host.className = 'select';"
    "  Object.assign(host.dataset, {id: 'race', label: 'Race',"
    "                options: " + repr(RACE_OPTIONS) + "});"
    "  box.appendChild(host); window.buildSelect(host); });</script>"
)


async def test_an_answered_race_question_answers_its_gate_first(resume, tmp_path):
    # seen live (Oportun, phData): the race select appears only once the
    # Hispanic/Latino question is answered; the answer to that comes from facts
    plan = [*full_plan(resume), f("race", "Race", "select", "Asian", required=False,
                                  voluntary=True)]  # fmt: skip
    browser = FixtureBrowser({"job-boards.greenhouse.io": form_html(BEHIND_THE_GATE)})
    report = await run(browser, plan, tmp_path, hispanic="No")
    race = next(x for x in report["fields"] if x["id"] == "race")
    assert report["status"] == "filled" and report["warnings"] == [], report["warnings"]
    assert race["ok"] and race["got"] == "Asian"

    # without your Hispanic/Latino answer nothing is guessed: a warning
    report = await run(FixtureBrowser({"job-boards.greenhouse.io": form_html(BEHIND_THE_GATE)}),
                       plan, tmp_path)  # fmt: skip
    assert report["warnings"] == ["Race: could not be filled"]


async def test_a_declined_race_question_is_declined_at_its_gate(resume, tmp_path):
    # Live forms render the API's "race" question as a Hispanic/Latino select
    # first; the race select appears only once that one is answered.
    extra = (
        '<div class="select" data-id="hispanic_ethnicity" data-label="Are you Hispanic/Latino?" '
        'data-options=\'["Yes", "No", "Decline To Self Identify"]\'></div>'
    )
    decline = "Decline To Self Identify"
    plan = [
        *full_plan(resume),
        f("race", "Race", "select", decline, required=False, voluntary=True),
    ]
    report = await run(
        FixtureBrowser({"job-boards.greenhouse.io": form_html(extra)}), plan, tmp_path
    )
    race = next(x for x in report["fields"] if x["id"] == "race")
    assert report["status"] == "filled" and report["warnings"] == []
    assert race["ok"] and race["got"] == "Decline To Self Identify"
