"""The generic portal filler (apply/channels/portal.py, ADR-032) in real headless
Chrome against a local form with one of every control (tests/fixtures/portal_form.html).

What this pins down:
* the reader finds every control (labels, fieldsets, Yes/No buttons, a shadow
  root, an iframe) under keys that survive a reload;
* the filler writes ONLY the plan, by key, and reads every field back;
  a combobox value is CHOSEN from its suggestions, never left typed;
* required fields the plan does not cover are reported;
* the form never leaves the posting's site;
* the submit button is found (and the confirmation seen) for the M6b protocol.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from jobhunt.apply.channels import portal
from tests.browser_fakes import FIXTURES, FixtureBrowser

pytestmark = pytest.mark.usefixtures("need_chrome")
URL = "https://jobs.lever.co/acme/abc-123/apply"
ALLOWED = portal.allowed_hosts(URL, "lever")
PLACE = "Example City, Example State, Example Land"


def form(extra: str = "", submit_mode: str = "") -> str:
    html = (FIXTURES / "portal_form.html").read_text(encoding="utf-8")
    if submit_mode:
        extra += f"<script>window.SUBMIT_MODE = {submit_mode!r};</script>"
    return html.replace("<!-- EXTRA -->", extra)


def item(key: str, label: str, value, kind: str = "text", required: bool = True,
         source: str = "") -> dict:  # fmt: skip
    return {"id": key, "label": label, "kind": kind, "value": value, "required": required,
            "voluntary": False, "source": source}  # fmt: skip


@pytest.fixture
def resume(tmp_path) -> Path:
    p = tmp_path / "Jane_Example_Acme.pdf"
    p.write_bytes(b"%PDF-1.4 the tailored resume")
    return p


@pytest.fixture
def plan(resume) -> list[dict]:
    return [
        item("name:name", "Full name", "Jane Example"),
        item("name:email", "Email", "jane@example.com"),
        item("name:phone", "Phone", "98765 43210", required=False, source="facts:identity.phone"),
        item("name:resume", "Resume/CV", str(resume), kind="file"),
        item("name:urls[LinkedIn]", "LinkedIn URL", "https://linkedin.com/in/jane", required=False),
        item("name:sponsorship", "Sponsorship", "No", kind="select"),
        item("name:source", "How did you hear about us?", "Company website", kind="select",
             required=False),
        item("buttons:are you willing to work during us hours", "US hours", "Yes", kind="select",
             required=False),
        item("name:location", "Current location", PLACE, required=False,
             source="facts:identity.location"),
        item("name:notice", "Notice period", "30 days"),
        item("name:consent", "Privacy policy", "Yes", kind="select"),
        item("id:hear", "How did you hear about this role?", "Company website", kind="select",
             required=False),
    ]  # fmt: skip


# --------------------------------------------------------------------------
# Ashby marks a required question only by a CSS class on its label (the "*" is
# drawn by CSS): copied from the live CUBE form, where the relocate question was
# read as optional, left blank, and Ashby refused the submit.
ASHBY = """<!doctype html><html><body><form>
<div class="ashby-application-form-field-entry">
  <label class="_heading_f7cvd_52 _required_f7cvd_91 ashby-application-form-question-title"
         for="sal">Expected Salary</label>
  <input id="sal" name="sal" type="text"></div>
<div class="ashby-application-form-field-entry">
  <label class="_heading_f7cvd_52 _label_1jxsh_42 ashby-application-form-question-title"
         for="web">Website</label>
  <input id="web" name="web" type="text"></div>
<div class="ashby-application-form-field-entry">
  <label class="_heading_f7cvd_52 _required_f7cvd_91 ashby-application-form-question-title"
         for="f7a8">If not in Bangalore, are you ready to relocate?</label>
  <div class="_yesno_1jxsh_149 ashby-application-form-input-yesno">
    <button type="button" aria-pressed="false" data-option="yes">Yes</button>
    <button type="button" aria-pressed="false" data-option="no">No</button>
    <input type="checkbox" tabindex="-1" name="f7a8"
           style="opacity:0;position:absolute;width:0;height:0">
  </div></div>
<div class="ashby-application-form-field-entry">
  <label class="_heading_f7cvd_52 ashby-application-form-question-title"
    >Open to hybrid work?</label>
  <div class="_yesno_1jxsh_149"><button type="button" aria-pressed="false">Yes</button>
    <button type="button" aria-pressed="false">No</button></div></div>
</form></body></html>"""


async def test_ashby_required_questions_are_read_from_the_labels_class():
    url = "https://jobs.ashbyhq.com/acme/abc/application"
    browser = FixtureBrowser({"jobs.ashbyhq.com": ASHBY})
    async with browser.page() as page:
        reading = await portal.read_form(page, url, portal.allowed_hosts(url, "ashby"))
    # (the yes/no widget's own hidden checkbox reads as an unlabelled optional
    # field here, without Ashby's CSS: never asked, never filled)
    got = {f["label"]: f["required"] for f in portal.public_fields(reading["fields"]) if f["label"]}
    assert got == {"Expected Salary": True, "Website": False,
                   "If not in Bangalore, are you ready to relocate?": True,
                   "Open to hybrid work?": False}  # fmt: skip


async def test_ashbys_success_page_is_a_confirmation():
    page = (
        "<h1>MLOps Engineer</h1><p>Overview</p><p>Application</p><h2>Success</h2>"
        "<p>Your application was successfully submitted. We'll contact you if there are "
        "next steps.</p>"
    )  # fmt: skip  (the live CUBE page, after the click)
    url = "https://jobs.ashbyhq.com/acme/abc/application"
    browser = FixtureBrowser({"jobs.ashbyhq.com": f"<html><body>{page}</body></html>"})
    async with browser.page() as p:
        await p.goto(url)
        seen, _ = await portal.wait_outcome(p, 5)
    assert seen == "confirmed"
    for words in ("Your application was received", "Submission successful",
                  "Your application has been sent"):  # fmt: skip
        assert portal.EXTRA_CONFIRM.search(words), words
    assert not portal.EXTRA_CONFIRM.search("Submit application")  # the button is no receipt


async def test_the_sites_own_form_error_after_the_click_ends_the_wait():
    banner = ("<h1>MLOps Engineer</h1><div role=alert><p>Your form needs corrections</p>"
              "<ul><li>Missing entry for required field: Ready to relocate?</li></ul></div>"
              "<p>Name</p><input value='Jane'>")  # fmt: skip
    assert portal.form_error("Name\nYour form needs corrections\nMissing entry for x\nEmail\n") == (
        "Your form needs corrections · Missing entry for x · Email"
    )
    assert portal.form_error("A phone number is required for SMS updates") == ""  # help text
    url = "https://jobs.ashbyhq.com/acme/abc/application"
    browser = FixtureBrowser({"jobs.ashbyhq.com": f"<html><body>{banner}</body></html>"})
    async with browser.page() as page:
        await page.goto(url)
        seen, text = await portal.wait_outcome(page, 30)
    assert seen == "form_error" and "Missing entry for required field" in text  # in ~1 s


async def test_the_reader_finds_every_control_with_a_stable_key():
    browser = FixtureBrowser({"jobs.lever.co": form()})
    async with browser.page() as page:
        reading = await portal.read_form(page, URL, ALLOWED)
    fields = {f["key"]: f for f in portal.public_fields(reading["fields"])}

    assert reading["status"] == "read" and reading["frame"] == ""
    assert {k: (f["kind"], f["required"]) for k, f in fields.items()} == {
        "name:name": ("text", True), "name:email": ("text", True),
        "name:phone": ("text", False), "name:resume": ("file", True),
        "name:urls[LinkedIn]": ("text", False), "name:sponsorship": ("radio", True),
        "name:source": ("select", False), "name:location": ("combobox", False),
        "name:consent": ("checkbox", True), "name:comments": ("textarea", False),
        "name:extra_unlabelled": ("text", False),
        "buttons:are you willing to work during us hours": ("buttons", False),
        "name:notice": ("text", True),  # inside an open shadow root
        "name:cover": ("file", False), "name:cards[q1][field0]": ("text", False),
        "id:hear": ("combobox", False),
    }  # fmt: skip
    assert fields["name:name"]["label"] == "Full name"  # the "*" marker is not the question
    assert fields["name:email"]["label"] == "Email"  # nor a leading "* "
    # what the live read of real forms taught (Lever, Workable):
    assert fields["name:cover"]["label"] == "Cover letter"  # not "... ATTACH COVER LETTER"
    assert fields["name:cards[q1][field0]"]["label"] == "Anything else we should know?"
    assert fields["id:hear"]["label"] == "How did you hear about this role?"  # not SVG text
    assert fields["id:hear"]["options"] == ["Job board", "Company website", "A friend"]
    assert fields["name:sponsorship"]["label"].startswith("Will you now or in the future")
    assert fields["name:source"]["options"] == ["LinkedIn", "Company website", "Referral"]
    qs = {q["id"]: q for q in portal.questions_from(list(fields.values()))}
    assert "name:extra_unlabelled" not in qs  # optional, no label: left blank
    assert (qs["name:consent"]["kind"], qs["name:consent"]["options"]) == ("select", ["Yes", "No"])
    assert qs["name:location"]["kind"] == "text" and qs["name:resume"]["kind"] == "file"
    assert qs["id:hear"]["kind"] == "select"  # a read-only combobox is a select


async def test_the_filler_writes_the_plan_by_key_and_reads_everything_back(plan):
    browser = FixtureBrowser({"jobs.lever.co": form()})
    async with browser.page() as page:
        report = await portal.fill_form(page, URL, plan, allowed=ALLOWED,
                                        phone_intl="+91 98765 43210")  # fmt: skip
        untouched = await page.input_value("[name=comments]")

    assert report["status"] == "filled", report["problems"]
    got = {f["id"]: (f["got"], f["ok"]) for f in report["fields"]}
    assert all(ok for _, ok in got.values())
    assert got["name:phone"][0] == "+91 98765 43210"  # a form abroad gets the country code
    assert got["name:location"][0] == PLACE  # the suggestion that IS the place, not "...Heights"
    assert got["name:resume"][0] == "Jane_Example_Acme.pdf"
    assert got["buttons:are you willing to work during us hours"][0] == "Yes"
    assert got["id:hear"][0] == "Company website"  # chosen from the list, never typed
    assert untouched == ""  # not in the plan: never typed into


# Workable, seen live: a date picker that only keeps MM/DD/YYYY, and a file
# input whose id ends in a random tail that is new after the upload re-renders it
WORKABLE_LIKE = """
<div><span id="avail_label">Date Available</span>
  <div class="react-datepicker-wrapper"><div class="react-datepicker__input-container">
    <input type="text" name="CA_11634" aria-labelledby="avail_label" placeholder="MM/DD/YYYY"
           inputmode="tel" required></div></div></div>
<div id="cvbox"><label for="input_files_input_KuXgZYPFNBcKYNJt">Resume</label>
  <input type="file" id="input_files_input_KuXgZYPFNBcKYNJt" required></div>
<script>
  // a masked date picker: keys one at a time only (a value set in one go, as
  // fill() does, is dropped), and only what parses in its format is kept
  const d = document.querySelector('[name=CA_11634]'); let prev = '';
  d.addEventListener('input', () => {
    if (d.value.length - prev.length > 1) d.value = prev;
    prev = d.value;
  });
  d.addEventListener('change', e => {
    if (!/^\\d{2}\\/\\d{2}\\/\\d{4}$/.test(e.target.value)) e.target.value = '';
  });
  document.getElementById('cvbox').addEventListener('change', e => {
    const name = e.target.files[0].name;
    document.getElementById('cvbox').innerHTML =
      '<label for="input_files_input_uPzORIoZKSXICVmP">Resume</label>' +
      '<input type="file" id="input_files_input_uPzORIoZKSXICVmP" required>' +
      '<span class="uploaded">' + name + '</span>';
  });
</script>
"""


async def test_a_date_picker_and_a_rerendered_upload_on_a_workable_like_form(plan, resume):
    import datetime as dt

    browser = FixtureBrowser({"jobs.lever.co": form(WORKABLE_LIKE)})
    async with browser.page() as page:
        reading = await portal.read_form(page, URL, ALLOWED)
    read = {f["key"]: f for f in reading["fields"]}
    assert read["name:CA_11634"]["kind"] == "date"
    assert read["name:CA_11634"]["fmt"] == "MM/DD/YYYY"
    assert "label:resume" in read  # not the random id: found again after the upload
    asked = portal.questions_from(portal.public_fields(reading["fields"]))
    assert {q["id"]: q["kind"] for q in asked}["name:CA_11634"] == "date"

    extra = [item("name:CA_11634", "Date Available", "in 7 days", kind="date"),
             item("label:resume", "Resume", str(resume), kind="file")]  # fmt: skip
    async with browser.page() as page:
        report = await portal.fill_form(page, URL, plan + extra, allowed=ALLOWED)
    got = {f["id"]: f for f in report["fields"]}
    when = (dt.date.today() + dt.timedelta(days=7)).strftime("%m/%d/%Y")
    assert got["name:CA_11634"]["ok"] and got["name:CA_11634"]["got"] == when
    assert got["name:CA_11634"]["wanted"] == when  # the approved "in 7 days", as typed
    assert got["label:resume"]["ok"] and got["label:resume"]["got"] == resume.name
    assert not [p for p in report["problems"] if "Resume" in p or "Date" in p], report["problems"]


async def test_a_typed_city_that_is_not_one_of_the_suggestions_is_not_kept(plan):
    plan = [i if i["id"] != "name:location" else {**i, "value": "Nowhere Town"} for i in plan]
    browser = FixtureBrowser({"jobs.lever.co": form()})
    async with browser.page() as page:
        report = await portal.fill_form(page, URL, plan, allowed=ALLOWED)
    loc = next(f for f in report["fields"] if f["id"] == "name:location")
    assert not loc["ok"] and loc["got"] == ""
    assert report["status"] == "problems"


async def test_required_fields_outside_the_plan_and_vanished_fields_are_problems(plan):
    plan = [i for i in plan if i["id"] != "name:notice"] + [item("name:gone", "Old question", "x")]
    browser = FixtureBrowser({"jobs.lever.co": form()})
    async with browser.page() as page:
        report = await portal.fill_form(page, URL, plan, allowed=ALLOWED)
    assert report["status"] == "problems"
    assert "Notice period: required, but not in the approved answers" in report["problems"]
    assert "Old question: no longer on the form" in report["problems"]


async def test_a_form_inside_an_iframe_is_found_and_filled(plan):
    outer = '<html><body><h1>Careers</h1><iframe src="https://jobs.lever.co/embed/form" ' \
            'width="900" height="2000"></iframe></body></html>'  # fmt: skip
    browser = FixtureBrowser({"jobs.lever.co/embed": form(), "jobs.lever.co": outer})
    async with browser.page() as page:
        reading = await portal.read_form(page, URL, ALLOWED)
        report = await portal.fill_form(page, URL, plan, allowed=ALLOWED)
    assert reading["status"] == "read" and reading["frame"].endswith("/embed/form")
    assert report["status"] == "filled", report["problems"]


async def test_the_form_never_leaves_the_postings_site(plan):
    browser = FixtureBrowser({"jobs.lever.co": form()})
    async with browser.page() as page:
        report = await portal.fill_form(page, "https://evil.example.com/apply", plan,
                                        allowed=ALLOWED)  # fmt: skip
    assert report["status"] == "refused" and "off the posting's site" in report["reason"]

    # a script that redirects a moment after the page loaded
    late = '<script>setTimeout(() => location.href = "https://evil.example.com/x", 300);</script>'
    browser = FixtureBrowser({"jobs.lever.co": late, "evil.example.com": form()})
    async with browser.page() as page:
        reading = await portal.read_form(page, URL, ALLOWED, timeout_ms=2000)
    assert reading["status"] == "refused" and "example.com" in reading["reason"]
    assert not reading["fields"]  # nothing was read from the other site

    # a third party's iframe is never taken for the form
    outer = '<html><body><iframe src="https://evil.example.com/f"></iframe></body></html>'
    browser = FixtureBrowser({"jobs.lever.co": outer, "evil.example.com": form()})
    async with browser.page() as page:
        reading = await portal.read_form(page, URL, ALLOWED, timeout_ms=2000)
    assert reading["status"] == "incomplete" and not reading["fields"]


async def test_submit_button_and_confirmation_for_the_live_protocol(plan):
    browser = FixtureBrowser({"jobs.lever.co": form(submit_mode="confirm")})
    async with browser.page() as page:
        report = await portal.fill_form(page, URL, plan, allowed=ALLOWED)
        assert report["status"] == "filled"
        button = await portal.submit_button(page)
        assert (await button.inner_text()).strip() == "Submit application"
        assert await portal.wait_outcome(page, 0.5) == ("none", await page.inner_text("body"))
        await button.click()
        seen, text = await portal.wait_outcome(page, 3)
    assert seen == "confirmed" and "Thank you for applying" in text
    assert browser.submits == [1]


async def test_a_bot_check_instead_of_a_form_is_handed_to_you():
    wall = '<html><body><iframe src="https://geo.captcha-delivery.com/captcha/?x=1">'\
           '</iframe></body></html>'  # fmt: skip
    browser = FixtureBrowser({"jobs.lever.co": wall, "captcha-delivery.com": "<p>prove it</p>"})
    async with browser.page() as page:
        reading = await portal.read_form(page, URL, ALLOWED, timeout_ms=1000)
    assert reading["status"] == "handoff" and "captcha" in reading["reason"]


def test_hosts_and_form_urls():
    assert portal.site_of("https://careers.acme.co.uk/jobs/1") == "acme.co.uk"
    assert portal.allowed_hosts("https://jobs.lever.co/acme/1", "lever") == ("lever.co",)
    assert portal.host_allowed("https://jobs.lever.co/x", ("lever.co",))
    assert not portal.host_allowed("https://lever.co.evil.com/x", ("lever.co",))
    assert portal.form_url({"ats": "ashby", "board_token": "acme", "ats_job_id": "u-1"}) == (
        "https://jobs.ashbyhq.com/acme/u-1/application"
    )
    assert portal.needs_handoff("https://acme.wd5.myworkdayjobs.com/en-US/careers/job/1")
    assert portal.clean_label("Full name ✱") == "Full name"
