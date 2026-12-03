---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/browser]
source: src/jobhunt/apply/channels/greenhouse.py, src/jobhunt/apply/channels/portal.py, src/jobhunt/apply/submit.py
milestone: M6a
aliases: [readback, compare_readback, fill and read back]
---
# Read-back

> **In one sentence:** after filling a form, read every field's value back from the page and compare it with what was planned; a field that cannot be read counts as wrong.

## Why it matters here
A fill call proves nothing: React re-renders drop values, file inputs disappear, comboboxes keep typed text that was never chosen. Your approval should cover what the form **held**, not what the code meant to type ([[ADR-029-greenhouse-dry-run-fill]]).

## How jobhunt uses it
- Greenhouse: `fill_form` → `_read_back` in [[apply-channels-greenhouse]]; portal forms: `read` / `matches` in [[apply-channels-portal]]; both wait `READBACK_SETTLE_MS` (500 ms) first.
- Both also report required fields the plan did not cover (`unfilled_required`), instead of guessing.
- The packet carries every field as read back (`packet_form` in [[apply-form]]), so the [[Approval packet hash]] covers it.
- At submit time the form is filled again and `compare_readback` ([[apply-submit]]) diffs it with the approved read-back: any difference → nothing clicked, back to approval.

## The shape
```python
def compare_readback(approved: list[dict], fresh: dict) -> list[str]:
    ...  # every difference is a reason not to click
```

## Gotchas
- Greenhouse replaces the `<input type=file>` with the file's name: read the name display, not `input.files`.
- With `READBACK_SETTLE_MS = 0` the dropped-value test passes only sometimes — worse than failing.

## Learn more
[[Ch12-browser-nodes]] · [[Ch13-side-effects]] · [[Test suite#test_greenhouse_form.py]]

## Related
[[Fail closed]] · [[Field key]] · [[Dry run vs live]] · [[Failure snapshot]] · [[Approval packet hash]]
