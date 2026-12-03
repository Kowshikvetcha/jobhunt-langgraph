---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/browser]
source: src/jobhunt/apply/channels/portal.py
milestone: M6c
aliases: [labelOf, label order, aria-labelledby, field's own block]
---
# Accessible name

> **In one sentence:** the name a browser gives a control for assistive technology, found in a fixed order — `aria-labelledby`, `aria-label`, `<label>`, … — which jobhunt's form reader follows to learn each field's question.

## Why it matters here
Lever, Ashby, Workable and others publish no form API: the question must be read from the page. Following the accessibility order reads most forms with code alone, so the [[Form agent]] rarely runs (0 model calls on the real forms checked in M6c).

## How jobhunt uses it
`labelOf` in `ENUMERATE_JS` ([[apply-channels-portal]]) tries, in order:
1. `aria-labelledby` (the referenced elements' rendered text);
2. `aria-label`;
3. `<label for=id>`, then a wrapping `<label>` — text **without** the control's own box (`besides()`);
4. the field's own block: the largest ancestor holding only this field's controls (Lever's custom question cards);
5. only then `placeholder` / `title`.
A required field still without a label sends the page to the form agent.

## The shape
```js
if (!t) t = txt(el.getAttribute('aria-label'));
if (!t && el.id) { const l = root.querySelector('label[for="' + CSS.escape(el.id) + '"]');
                   if (l) t = besides(l, [el]) || txt(l.innerText); }
if (!t) t = block([el]);
if (!t) t = txt(el.getAttribute('placeholder')) || txt(el.getAttribute('title'));
```

## Gotchas
- Rendered text only (`innerText`, nothing of an `<svg>`): Workable's icon fallback "SVGs not supported by this browser." was read as a label.
- Lever's `<label>` also holds the "ATTACH RESUME/CV" button text; a placeholder like "Type your response" is no question.
- The walk includes open shadow roots.

## Learn more
[[Ch14-agents]] · [[ADR-032-portal-forms-read-from-the-page]]

## Related
[[Field key]] · [[Form agent]] · [[Workflow vs agent]] · [[apply-channels-portal]]
