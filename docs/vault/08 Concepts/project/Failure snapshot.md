---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/browser]
source: src/jobhunt/core/browser.py
milestone: M6a
aliases: [snapshot, screenshot on failure, prune_snapshots]
---
# Failure snapshot

> **In one sentence:** when a form step goes wrong, `snapshot()` saves a full-page screenshot and the page's HTML (with URL and a note) under `state/artifacts/snapshots/<date>/`, so a layout change can be diagnosed instead of guessed.

## Why it matters here
Someone else's site changes without notice; a page cannot be checkpointed or reopened days later. The snapshot is the only evidence of what the browser saw.

## How jobhunt uses it
- `snapshot(page, base, job_id, tag, note, keep_days=14)` in [[core-browser]]; **never raises**.
- Called from `fill_form` / `read_form` in [[apply-nodes]] on problems and from [[apply-submit]] around submit outcomes.
- `prune_snapshots` deletes folders older than `[browser] snapshot_keep_days` (14) ([[config-settings]]).
- Snapshots live in the [[Artifacts folder]]; the console serves files from `state/artifacts` only.

## The shape
```python
await page.screenshot(path=str(stem.with_suffix(".png")), full_page=True,
                      timeout=SCREENSHOT_TIMEOUT_MS)       # first: it has a timeout
html = await page.content()                                 # skipped if the renderer hung
```

## Gotchas
- Screenshot first: it has a timeout, so a hung renderer fails fast and the HTML step (which has none) is skipped.
- Snapshots may contain your filled-in data: they stay in gitignored `state/`.

## Learn more
[[Ch12-browser-nodes]] · [[ADR-028-browser-layer]]

## Related
[[Read-back]] · [[Launch vs attach]] · [[Errors as data]] · [[Artifacts folder]] · [[Runbook - troubleshooting]]
