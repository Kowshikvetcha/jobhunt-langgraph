---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/safety]
source: src/jobhunt/core/context.py, src/jobhunt/apply/state.py, src/jobhunt/apply/submit.py
milestone: M3
aliases: [dry run, dry_run, live mode, mode, approved_dry_run]
---
# Dry run vs live

> **In one sentence:** a dry run does every step of an application except the irreversible one — the form is filled and read back, never submitted; `mode` is fixed per thread when it starts.

## Why it matters here
You can exercise the whole pipeline (tailor, answers, a real browser fill) against real postings with no risk, and "live" stays a deliberate choice per attempt.

## How jobhunt uses it
- `state["mode"]` (`dry_run` / `live`) in [[apply-state]] is set from `ApplicationInput` at `jobhunt apply` (`--live` for live) and saved with the thread; [[table-applications]] has a `mode` column too.
- `AppContext.mode` ([[core-context]]) defaults to `dry_run` everywhere.
- Gate 2 in `submit` ([[apply-submit]]): unless **both** the thread's and the run's mode are `live`, the outcome is `approved_dry_run` and nothing is sent.
- Live additionally needs `[submit] enabled` and your per-run permission ([[Permission in context]]). The [[runner]] may start live threads but never submits.

## The shape
```python
if state["mode"] != "live" or getattr(ctx, "mode", "dry_run") != "live":
    return {"outcome": {"status": "approved_dry_run", "submitted": False},
            "events": [f"{utc_now()} dry run: approved, nothing submitted"]}
```

## Gotchas
- A dry-run fill is safe to repeat: if the process dies mid-fill, `jobhunt continue` fills again.
- The console shows a LIVE banner and asks two acts (tick + type the company) for a live approval.

## Learn more
[[Ch08-interrupts]] · [[Ch12-browser-nodes]] · [[Ch13-side-effects]] · [[ADR-029-greenhouse-dry-run-fill]]

## Related
[[Permission in context]] · [[At most once]] · [[Runtime context]] · [[Safety model]] · [[CLI reference#jobhunt apply]]
