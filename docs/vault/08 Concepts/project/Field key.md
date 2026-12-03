---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/browser]
source: src/jobhunt/apply/channels/portal.py
milestone: M6c
aliases: [key, name:, id:, label:, keyOf]
---
# Field key

> **In one sentence:** how a form field is found again after a reload, possibly days later: `name:<name>`, else `id:<stable id>`, else `label:<text>`, with `#2`, `#3` for repeats.

## Why it matters here
The form is read before your approval, filled again at submit time and read back both times. All three must address "the same field" on different page loads; on non-Greenhouse forms the key is also the question's id.

## How jobhunt uses it
- `keyOf` inside `ENUMERATE_JS` in [[apply-channels-portal]]; `PortalField.key`.
- Rejects unstable ids: `UNSTABLE_ID` (React `:r3:`, `react-select-…`, `mui-…`) and `RANDOM_TAIL` (mixed-case or UUID tails) fall back to the label key.
- `questions_from` makes the page's fields the answers subgraph's questions; the filler writes and reads by key; the form agent's `FieldLabel.key` must be one `list_fields` returned ([[Tools and ToolRuntime]]).
- The `data-jh-id` tags the enumerator writes are valid only until the next enumeration.

## The shape
```js
const keyOf = (el, label) => {
  const nm = el.getAttribute('name') || '';
  if (nm) return 'name:' + nm;
  if (el.id && !UNSTABLE_ID.test(el.id) && !RANDOM_TAIL.test(el.id)) return 'id:' + el.id;
  return 'label:' + label.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim().slice(0, 60);
};
```

## Gotchas
- First live day on a Workable form: the résumé input's id ended in a random tail, new on every load and again after upload, so the read-back saw a "new" required field. Hence `RANDOM_TAIL`.

## Learn more
[[Ch14-agents]] · [[ADR-032-portal-forms-read-from-the-page]] · [[Test suite#test_portal_form.py]]

## Related
[[Accessible name]] · [[Read-back]] · [[Form agent]] · [[apply-channels-portal]]
