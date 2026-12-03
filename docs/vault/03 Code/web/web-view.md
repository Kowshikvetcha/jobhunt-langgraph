---
type: module
tags: [jobhunt/module, jobhunt/web, jobhunt/console]
source: src/jobhunt/web/view.py
milestone: M9
aliases: [web/view.py, jobhunt.web.view, view model]
---

# web/view.py

> **The console's view model: turns store rows into what a page draws (buckets, donut segments, funnel bars, cap meters, the stepper). No SQL and no HTML.**

## Purpose

The stores return counts and rows. This module turns them into display-ready numbers, so the templates only loop and print, and the arithmetic (percentages, log-scaled bars, SVG dash offsets) stays testable on plain dicts. Charts are SVG drawn on the server from these numbers, so the page needs no chart library and no inline style, both of which the console's [[Content Security Policy]] forbids.

## Where it sits

- **Used by:** [[web-app]] (`overview`, `bucket`, `steps`, and as Jinja globals and filters: `BUCKETS`, `bucket`, `STAGE_TONES`, `MAIL_TONES`, `VERDICTS`, `when`).
- **Reads:** the dicts from `ApplicationStore.overview()` in [[core-applications]] and `[caps]` from [[config-settings]].
- **Calls:** nothing in jobhunt.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `SENT` | const | outcomes that reached the company: `submitted`, `applied_by_you` |
| `BUCKETS` | const | sent, waiting, running, dry_run, declined, other → (label, tone) |
| `NOT_STARTED` | const | qualified / needs_me jobs with no application → (label, tone) |
| `REPLY_STAGES` | const | offer, interview, assessment, rejection |
| `STAGE_TONES` / `MAIL_TONES` / `VERDICTS` | consts | CSS tone per job stage, mail category, triage verdict |
| `bucket(stage, outcome)` | function | one application's bucket in the dashboard's words |
| `bucket_counts(outcomes)` | function | totals per bucket from `overview()["outcomes"]` |
| `donut(parts)` | function | ring segments: `stroke-dasharray` = percentage, offset where the previous one ended |
| `log_width(n, top)` | function | bar width in % on a log scale (minimum 2 %) |
| `overview(data, caps)` | function | buckets, ring, funnel (postings → kept → started → sent → replies, with step rates), cap meters, KPI numbers |
| `STEPS` | const | review, questions, approval, sent |
| `steps(app, kind)` | function | each step done / current / todo / stopped; a hand-off takes the approval's place |
| `when(iso)` | function | `2026-12-01T07:07:48Z` → `Dec 1, 07:07` (Jinja filter) |

## How it works

The donut is an SVG circle with radius 15.9155, so its circumference is 100 and each segment's dash length equals its percentage. The offset starts at 25 (twelve o'clock) and moves back by each earlier segment. A 0.8 gap separates segments. The funnel uses a log scale so 20,000 postings and 6 sent fit on one axis.

```mermaid
flowchart LR
    S[ApplicationStore.overview] --> O[view.overview]
    O --> R[ring segments]
    O --> F[funnel bars + rates]
    O --> M[cap meters]
    R & F & M --> T[home.html SVG / bars]
```

## Design decisions

- [[ADR-044-console-redesign]] — view model, server-side SVG, no chart library.
- [[ADR-040-web-console]] — the buckets mirror the application stages.

## Concepts used

[[Application stages]] · [[Job progress stages]] · [[Content Security Policy]]

## Libraries

[[lib-python-stdlib]] (`math`, `datetime`)

## Config and data

`[caps] portal_per_day` and `naukri_per_day` in [[config-settings]].

## Tests

[[Test suite#test_console_view.py]] (buckets, donut maths, log widths, stepper states, and a check that templates contain no inline script or style).

## Gotchas

- `# LEARN:` a small view model keeps Jinja to loops and prints and keeps the maths testable.
- A job triage qualified skips review, and a form without questions skips questions, but the stepper still shows all four steps (as done) so every page looks the same.
- `when` prints UTC; [[web-static]]'s script adds a relative "ago" in your local time.

## Related

- [[web-app]]
- [[web-templates]]
- [[web-static]]
- [[core-applications]]
- [[Web console]]
- [[pkg-web]]
