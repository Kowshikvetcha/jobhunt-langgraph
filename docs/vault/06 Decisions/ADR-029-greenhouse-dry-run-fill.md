---
type: adr
tags: [jobhunt/adr, jobhunt/browser, jobhunt/application]
source: docs/decisions/ADR-029-greenhouse-dry-run-fill.md
milestone: M6a
aliases: [ADR-029, "ADR 029", Greenhouse dry-run fill]
---

# ADR-029: Greenhouse forms are filled in a dry run — approved answers only, everything read back, the form as read back in the packet

> **A `fill_form` node after the join and before `prepare` fills the real form from approved answers, reads every field back (an unreadable field counts as wrong), reports unplanned required fields, screenshots, and never submits.**

## Status
Accepted · **M6a** · 2026-11-30

## Context
- The packet held the résumé and answers but not the form itself; what a field ends up holding can differ from what was typed (re-renders, dropdown quirks, a country shown as its calling code, a file input that disappears).
- The old filler skipped any field whose read-back raised (fail open) and hard-coded the phone's country. Some required fields exist only on the page, not in the API.

## Decision
- **Option 3:** a separate `fill_form` node.
- `apply/form.form_plan` maps answer items with status `ok` to `FieldPlan`s (résumé field gets the tailored PDF; phone and city get their own kinds; non-required self-identification is `voluntary`). Skipped items stay blank.
- `greenhouse.fill_form` opens the embed form (refuses a redirect off greenhouse.io), fills each kind (text, react-select, checkboxes, phone + country picker, geocoded city by clicking a suggestion, file), waits `READBACK_SETTLE_MS`, then reads **every** field back.
- Matching stays strict (`match_option`); the city accepts only a suggestion that *is* the city (`place_score`); the country accepts its calling code derived from `data/facts.toml`.
- Required controls still empty and not in the plan are reported as problems.
- Status `filled` / `problems` (voluntary failures are warnings), else `refused`, `error`, `blocked`, `not_supported`, `skipped`; a snapshot for anything but `filled`.
- The packet's `form` (label, wanted and read-back value, problems, warnings, screenshot path) is covered by the packet hash. `GRAPH_VERSION = "application-v4"`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Fill at submit time only | you approve answers blind to the form |
| Fill inside `prepare` | a browser side effect in the node that builds the hashed packet |
| **A `fill_form` node before `prepare`** (chosen) | side effect isolated, result approved |

## Consequences / trade-offs
- You approve what the form *held* when read back, with a screenshot.
- M6b's submit must refill and re-verify before clicking, and refuse unless it matches.
- Only Greenhouse was filled until M6c; optional unanswered fields stay blank.

## Where in the code
- [[apply-channels-greenhouse]] — `fill_form`, `pick_location`, `place_score`, `unfilled_required`
- [[apply-form]] — `form_plan`, `calling_code`, `packet_form`
- [[apply-nodes]] — `fill_form`
- [[answers-questions]] — `parse_greenhouse` (location, compliance)
- [[Test suite#test_greenhouse_form.py]] · [[Test suite#test_application_form.py]]

## Concepts
- [[Read-back]] · [[Fail closed]] · [[Dry run vs live]]
- [[Approval packet hash]] · [[Failure snapshot]] · [[Route interception]]

## Related ADRs
- [[ADR-020-approval-binding]] · [[ADR-023-answers-subgraph]] · [[ADR-028-browser-layer]]
- [[ADR-030-live-submit-protocol]] — the refill that must match

## Related
- [[Decisions MOC]]
- [[Ch12-browser-nodes]]
- [[Application (graph)]]
- [[CLI reference#jobhunt review]]
