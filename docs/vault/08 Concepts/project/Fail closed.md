---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/safety]
source: src/jobhunt/tailor/nodes.py, src/jobhunt/apply/channels/greenhouse.py, src/jobhunt/apply/submit.py, src/jobhunt/apply/form_agent.py
milestone: M5
aliases: [fail-closed, fail safe, unknown counts as failing]
---
# Fail closed

> **In one sentence:** when a check cannot confirm something, treat it as failing — and route the uncertain case to the safe outcome or to you, never to "probably fine".

## Why it matters here
Every mistake jobhunt can make goes out under your name. A wrong assumption should surface as a question or a revert, never as a duplicate application or an invented claim.

## How jobhunt uses it
- **Tailor** ([[tailor-nodes]] `check`): an item the judge gives no verdict for fails; an unreadable verdict or a spent budget fails every item; `compose` reverts failures to your wording.
- **Read-back** ([[apply-channels-greenhouse]], [[apply-channels-portal]]): a field that cannot be read counts as wrong ([[Read-back]]).
- **Submit** ([[apply-submit]]): any error after the click is `submit_unconfirmed` and you are asked ([[At most once]]).
- **Form agent** ([[apply-form-agent]] `check_reading`): a claim not backed by a snippet shown for that field is dropped; `required` is never lowered.
- **Answers**: the bank's reuse threshold leans toward asking; sensitive questions need an exact match ([[Answer bank]]).
- **Tracker**: a batch answer that fails its checks is re-asked alone, then left `unclassified` ([[Batched classification]]).

## The shape
```python
v = given.get(item["id"])
if v is None:  # fail closed: an item the judge skipped is not checked
    problems.append(checks.problem(item["id"], "judge", "no verdict returned"))
```

## Gotchas
- The old pipeline's read-back skipped fields on errors — fail open; the port reversed it.
- A test fixture once blocked its own submit; the protocol answered with a question, not a duplicate — the point of failing closed.

## Learn more
[[Ch11-workflow-patterns]] · [[Ch12-browser-nodes]] · [[Ch13-side-effects]]

## Related
[[Safety model]] · [[Read-back]] · [[At most once]] · [[Evaluator-optimizer]] · [[Prompt injection defence]]
