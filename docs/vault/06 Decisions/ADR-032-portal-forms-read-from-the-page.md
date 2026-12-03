---
type: adr
tags: [jobhunt/adr, jobhunt/browser, jobhunt/application]
source: docs/decisions/ADR-032-portal-forms-read-from-the-page.md
milestone: M6c
aliases: [ADR-032, "ADR 032", Portal forms read from the page]
---

# ADR-032: Other ATS forms are read from the page, by code first

> **A `read_form` node (beside `tailor`, before answers) reads Lever/Ashby/Workable/... forms in the browser: each field becomes a question keyed by a reload-stable field key, labelled in accessible-name order, same-site only.**

## Status
Accepted · **M6c** · 2026-11-30

## Context
- Greenhouse publishes its questions through an API; Lever, Ashby, Workable, SmartRecruiters, Recruitee and Breezy don't — the form exists only as a page.
- The old generic filler fell back to "the nearest preceding text" for unlabelled fields, which can attach one question's text to another field.

## Decision
- **Option 3:** one generic reader in code (ported and tightened); an agent only where code cannot read ([[ADR-033-form-agent-constrained-reader]]); a person where nothing should ([[ADR-034-handoff-to-you]]).
- **The page is the list of questions:** each field becomes a `Question` whose id is its key; the answers subgraph resolves it like Greenhouse's.
- **Keys:** `name:` attribute, else a stable `id:` (generated React ids excluded), else the label; repeats get `#2`.
- **Labels:** `aria-labelledby`, `aria-label`, `<label>` (without the control's own box text), then the field's own block, then placeholder/title. Rendered text only; no "nearest text" guess.
- **Kinds:** text, textarea, select, radio group, checkbox(es), Yes/No button pairs, combobox (typed or read-only), file; light DOM, open shadow roots, same-site/ATS iframes.
- **Filling:** only the plan, by key; never Enter; combobox values chosen from suggestions; strict read-back; unplanned required fields reported; phone in E.164.
- **Hosts:** the posting's own site or ATS domains only; redirects, off-site Apply links and third-party iframes refused.
- **Reveal:** a form behind exactly one "Apply"-like button is opened by clicking it; the button text is stored and clicked again at fill/submit.
- **Hand-off signals:** a password field, a captcha frame with no form, a Workday-like host.
- Live submit uses the M6b protocol via `apply/channels` (`target()`); security codes stay Greenhouse-only.

## Alternatives considered
| Option | Verdict |
|---|---|
| One filler per ATS with hand-written locators | precise, six front-ends to maintain |
| An LLM reads every form | a model call and a non-deterministic reading where code reads exactly |
| **Generic code reader, agent and human as fallbacks** (chosen) | deterministic for most forms |

## Consequences / trade-offs
- On real Lever, Ashby and Workable postings code named every required field — no model call.
- A label may include short help text; you see every label in the approval.
- SmartRecruiters' one-click page shows a bot check to a headless browser → handed to you.
- Forms that change between reading and filling fail closed.

## Where in the code
- [[apply-channels-portal]] — `ENUMERATE_JS`, `find_form_target`, `open_form`, `read_form`, `questions_from`, `fill_form`
- [[pkg-apply-channels]] — `target()`
- [[apply-nodes]] — `read_form`
- [[Test suite#test_portal_form.py]] · [[Test suite#test_portal_flow.py]]

## Concepts
- [[Field key]] · [[Accessible name]] · [[Read-back]] · [[Hand-off]] · [[Fail closed]]

## Related ADRs
- [[ADR-029-greenhouse-dry-run-fill]] · [[ADR-030-live-submit-protocol]]
- [[ADR-033-form-agent-constrained-reader]] · [[ADR-034-handoff-to-you]]

## Related
- [[Decisions MOC]]
- [[Ch14-agents]]
- [[Application (graph)]]
