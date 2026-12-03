---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/serving]
source: src/jobhunt/core/applications.py, src/jobhunt/web/app.py, src/jobhunt/runner.py, src/jobhunt/apply/driver.py
milestone: M9
aliases: [queued decision, resume_requests, queue_request, apply_request, LiveNeedsYou]
---
# Resume requests queue

> **In one sentence:** a decision made in the console while another process holds the thread's lease is stored in `resume_requests` and applied later by the daily run — except a live approval, which is never queued.

## Why it matters here
You should not have to wait for the daily run to free a thread before clicking Approve; but an approval applied later, unattended, must not send anything.

## How jobhunt uses it
- `resume_later` in [[web-app]]: on `Busy`, `ApplicationStore.queue_request(app_id, kind, payload)` ([[core-applications]]); kinds `decide`, `answer`, `handoff`, `sent` ([[table-resume_requests]]).
- `runner.step_requests` ([[runner]]): `open_requests` → `driver.apply_request` → `finish_request(id, result)`; still busy → next time.
- `apply_request` ([[apply-driver]]) raises `LiveNeedsYou` for an approval of a live thread and never passes submit permission.
- A live approval, `continue` or `start` that meets `Busy` tells you to try again in a minute.

## The shape
```python
if kind == "decide" and p["decision"] == "approve":
    app = await asyncio.to_thread(services.applications.get, app_id)
    if app["mode"] == "live":
        raise LiveNeedsYou(f"application #{app_id} is live: approve it yourself ...")
```

## Gotchas
- Applied from a queue, a live approval would either end the thread unsent (no permission in that run) or send while you are not looking ([[Permission in context]]).

## Learn more
[[Ch16-serving-graphs]] · [[ADR-040-web-console]] · [[Test suite#test_runner.py]] · [[Test suite#test_console.py]]

## Related
[[Leases]] · [[Web console]] · [[Daily run]] · [[Command resume]] · [[table-resume_requests]]
