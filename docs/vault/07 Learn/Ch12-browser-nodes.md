---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/browser]
source: docs/learn/12-browser-nodes.md
milestone: M6a
aliases: ["Chapter 12", "12 — Browser nodes"]
---

# Ch12 — Browser nodes: acting on a real site, and proving what you did

> **The browser is an injected dependency, never state; filling is its own node; every field is read back (fail closed) and the form *as read back* goes into the packet you approve. M7 adds attach mode for a logged-in site.**

## The problem
A page is live state that can't be checkpointed; the site is someone else's code that re-renders and changes; a wrong value in a submitted form can't be taken back. M6a fills the form for real in a **dry run** — fill, read back, screenshot, never submit.

```mermaid
flowchart LR
    load_job --> tailor & answers
    tailor --> fill_form
    answers --> fill_form
    fill_form["fill_form: fill, read back, scan, screenshot"] --> prepare
    prepare --> approve{{"approve: résumé + answers + form as read back"}}
```

## Concepts taught
- [[Dependency injection]] / [[Runtime context]] — `services.browser.page()` gives a page for one `async with`; state gets a report and paths, never a handle.
- Side effects in their own node — not in `approve` (re-runs on every resume), not in `prepare` (stays pure); a dry run is safe to repeat.
- [[Errors as data]] — environment failures (busy, no Chrome) **raise**; form problems are **data** in the packet.
- [[Launch vs attach]] — fresh Chrome per form vs your logged-in automation Chrome over CDP; one cross-process file lock.
- [[Failure snapshot]] — screenshot + HTML for diagnosis.
- [[Read-back]] / [[Fail closed]] — fill only from the plan, wait, read every field, unreadable = wrong, scan for unplanned required fields; voluntary self-ID failures are warnings.
- The API is not the page — country picker, geocoded city, disappearing file input, follow-up race question, EEOC selects only visible on the page.
- [[Route interception]] — `page.route` serves a local fixture for the real URL so the filler runs unchanged against a page that can't change.
- (M7) attach for a long read (`scan_site`) and a short look (`read_form` → `job_page()`); nothing clicked before approval.

## In this repo
- [[core-browser]] — `BrowserProvider.page()`, `FileLock`, `snapshot()`
- [[apply-channels-greenhouse]] — `fill_form`, `pick`, `pick_many`, `pick_location`, `place_score`, `file_name`, `unfilled_required`, `_read_back`
- [[apply-form]] — `form_plan`, `calling_code`, `packet_form`
- [[apply-nodes]] — `fill_form`
- [[answers-questions]] — `parse_greenhouse`
- [[discover-sources-naukri]] — `job_page`, `open_posting`, `scan`, `parse_cards`
- [[apply-channels-naukri]] — `wait_next`, `write`, `run_drawer`, `reread`
- [[Test fakes and fixtures]] — `FixtureBrowser`, fake Naukri site
- [[Test suite#test_greenhouse_form.py]] · [[Test suite#test_application_form.py]]

## Real runs (summarised)
- A live data-science form: 1 question asked; first read-back 13/15 (file input replaced after upload; race behind another select) → after two fixes 15/15; submit never pressed.
- Naukri read-only: 23 fresh postings parsed; "3+ weeks ago" ages were never read before (fixed); with full descriptions 7 of 10 qualified vs 3 of 23 on snippets.

## Gotchas we hit
- **A throwaway browser looks like a bot** (`navigator.webdriver` true) — every live Greenhouse submit drew an emailed code; forms now run in your automation Chrome (ADR-043); faking a human was ruled out.
- **The file input disappears** — read the name display instead.
- **The country shows as its calling code** — accepted, derived from your facts, never a fixed table.
- **A lookalike city** — `place_score` accepts only the city itself.
- **Values that vanish** after a React re-render — wait before reading back.
- **Waiting for a menu that's already open** cost 8 s per field.
- **Real Chrome is slow in tests** (~5 s each); upload pause patched out.
- **Attach mode needs the old scheduled task off.**

## Try it
- [[CLI reference#jobhunt doctor]] — "form browser" row
- [[CLI reference#jobhunt apply]] → [[CLI reference#jobhunt review]] (`--open`) → [[CLI reference#jobhunt approve]] (still a dry run)
- `headless = false` under `[browser]` to watch
- Experiments: `READBACK_SETTLE_MS = 0` (flaky pass — worse than failing); plain `startswith` instead of `place_score`; add a submit click and see the test fail.

## ADRs
- [[ADR-028-browser-layer]] · [[ADR-029-greenhouse-dry-run-fill]] · [[ADR-035-naukri-scan-in-the-browser]] · [[ADR-043-forms-in-your-chrome]]

## Next chapter
→ [[Ch13-side-effects]]

## Related
- [[Learn MOC]]
- [[Application (graph)]]
- [[lib-playwright]]
- [[lib-chrome-cdp]]
