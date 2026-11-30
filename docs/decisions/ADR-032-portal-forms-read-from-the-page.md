# ADR-032: Other ATS forms are read from the page, by code first

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M6c

## Context
Greenhouse publishes each form's questions through an API (M4) and its widgets
are known (M6a). Lever, Ashby, Workable, SmartRecruiters, Recruitee and Breezy
publish no such list: the form exists only as a page. Until M6c these jobs got
"standard questions" and no filler. The old pipeline had a generic filler
(jh/portal.py) that enumerated controls in the page and fell back to "the
nearest preceding text" for unlabelled fields: a guess that can attach one
question's text to another field.

## Options considered
1. **One filler per ATS**, with hand-written locators. Precise, but six modules to keep up with six front-ends.
2. **An LLM reads every form.** Flexible, but a model call (and a non-deterministic reading) for forms code can read exactly.
3. **One generic reader in code**, ported and tightened; an agent only where code cannot read (ADR-033); a person where nothing should (ADR-034).

## Decision
Option 3, in `apply/channels/portal.py`, called by a new `read_form` node that
runs beside `tailor` and before the answers subgraph.
- **The page is the list of questions.** Each field becomes a `Question` whose id is the field's key; the answers subgraph resolves them exactly as Greenhouse's (rules, bank, judged proposal, you).
- **Keys that survive a reload:** `name:` attribute, else a stable `id:` (generated React ids excluded), else the label; repeats get `#2`. Fill and refill find fields by key, days later.
- **Labels in the accessible-name order:** `aria-labelledby`, `aria-label`, `<label>` (without the text of the control's own box), then the field's own block (the largest ancestor holding only this field's controls), then placeholder/title. Rendered text only. No "nearest preceding text" guess.
- **Kinds:** text, textarea, select, radio group, checkbox, checkbox group, Yes/No button pairs, combobox (typed or read-only; a read-only one's options are read by opening it), file. Light DOM, open shadow roots, and iframes of the same site or an ATS.
- **Filling:** only the plan, by key; never Enter; combobox values chosen from suggestions; strict read-back (ADR-029); required fields outside the plan reported; a phone number with its country code (`phone_e164`) on these forms.
- **Hosts:** the form may only be on the posting's own site or the ATS's domains; a redirect, an "Apply" link elsewhere, or a third party's iframe is refused.
- **Reveal:** a posting page whose form is behind exactly one "Apply"-like button is opened by clicking it (no fields yet, same site); the button's text is stored and clicked again at fill and submit time.
- **Hand-off signals** found by code: a password field (an account), a captcha frame on a page with no form, a Workday-like host.
- **Live submit** uses the same M6b protocol through `apply/channels` (`target()`, `submit_button`, `wait_outcome`); security codes stay Greenhouse-only.

## Consequences
- On real Lever, Ashby and Workable postings, code named every required field: no model call (chapter 14's table lists what the live read changed).
- A label may include a short help text from the field's block; resolvers match on words, and you see every label in the approval.
- SmartRecruiters' one-click page shows a bot check to a headless browser: those jobs are handed to you.
- Forms that change between reading and filling fail closed ("no longer on the form", "required, but not in the approved answers").

## Links
- `src/jobhunt/apply/channels/portal.py`, `src/jobhunt/apply/nodes.py` (`read_form`)
- `tests/test_portal_form.py`, `tests/fixtures/portal_form.html`, `tests/test_portal_flow.py`
- https://www.w3.org/TR/accname-1.2/ (accessible name computation)
- ADR-029 (dry-run fill), ADR-030 (submit protocol), ADR-033, ADR-034
