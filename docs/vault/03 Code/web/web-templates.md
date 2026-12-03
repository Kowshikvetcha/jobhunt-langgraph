---
type: module
tags: [jobhunt/module, jobhunt/web, jobhunt/console]
source: src/jobhunt/web/templates/
milestone: M9
aliases: [web/templates, console templates, Jinja templates, _ui.html, base.html, app.html]
---

# web/templates/

> **Eight Jinja templates that draw the console: a shared shell, a macro library, and one page per route. Loops and prints only; every number comes from the view model.**

## Purpose

The HTML of the [[Web console]]. [[web-app]] renders them through `Jinja2Templates`, which escapes everything by default. That matters because job titles and mail subjects come from the internet. Templates contain **no inline `<script>` or `style=""`** (the [[Content Security Policy]] would block them); behaviour lives in `console.js` and looks in `console.css` ([[web-static]]). Bars and rings are SVG whose sizes come from [[web-view]].

## Where it sits

- **Rendered by:** [[web-app]] `page()`, which adds `token`, `nav` (active section, last run status, waiting count) and the Jinja globals `asset_v`, `BUCKETS`, `bucket`, `STAGE_TONES`, `MAIL_TONES`, `VERDICTS` and filters `artifact`, `when`.
- **Uses:** [[web-static]] (`/static/console.css?v=…`, `/static/console.js?v=…`, `favicon.svg`).

## Key contents

| Template | Route | What it shows |
|---|---|---|
| `base.html` | all | dark sidebar shell: brand, nav (Overview, Applications, Not applied, Progress & mail, Daily run) with waiting count, run-health footer, "Explanations" toggle |
| `_ui.html` | — | macro library (below) |
| `home.html` | `/` | five KPI tiles, the applied-vs-not ring, the funnel, today's cap meters, what waits, stuck attempts, queued decisions, board lanes (not applied / sent / recently ended) |
| `apps.html` | `/apps` | every attempt, filter chips per bucket, a search box |
| `jobs.html` | `/jobs` | jobs kept by triage with no application; qualified / needs_me filters; a notice when submit is off; Apply and Dry run buttons |
| `app.html` | `/app/{id}` | one attempt (see below) |
| `progress.html` | `/progress` | stage cards, applied jobs by stage, a "Track now" button with a live SSE terminal, forms to link unmatched mail, recent mail |
| `run.html` | `/run` | last run as a timeline with duration bars, waiting chips, run history |

### `_ui.html` macros

`sprite` (inline SVG symbol set: grid, layers, target, mail, activity, send, hourglass, ban, reply, check, x, alert, info, zap, arrow, search, external, file, spark, play, link, copy, shield) · `icon` · `navlink` · `chip` · `mode` (LIVE / DRY RUN badge) · `bar` (SVG bar) · `fit` (score + bar) · `when` (`<time>` that the script turns into "ago") · `status` · `empty` · `apply_form` (Apply live / Dry run → `POST /job/start`, `data-once`) · `hint` (one-line explanation) · `flash`.

### `app.html` by interrupt kind

| `payload.kind` | What the page offers |
|---|---|
| none, busy | "working" state; `<meta http-equiv="refresh">` every 3 s while busy |
| `review` | job, triage fit and reasons; approve or reject |
| `questions` | one input per question: select, multiselect, date or text; "Give up" (`data-confirm`) |
| `approve` | résumé diff, answers, the form as read back with screenshot, and the **live zone**: `packet_hash`, "send it" checkbox, type the company name |
| `handoff` | the form is yours to finish: "I applied" / "Skipped" |
| `check_sent` | "did it go through?": confirmed / not sent |

An aside shows facts and fit, and notes that the approval is bound to the packet hash. A timeline lists the thread's events.

## How it works

```mermaid
flowchart TD
    base[base.html shell] --> home & apps & jobs & app & progress & run
    ui[_ui.html macros] -.imported.-> base & home & apps & jobs & app & progress & run
    view[web/view.py numbers] --> home
```

## Design decisions

- [[ADR-044-console-redesign]] — one shell, macros, SVG charts, no inline script or style.
- [[ADR-040-web-console]] — every form carries the token; autoescape on.
- [[ADR-020-approval-binding]] — the approve form posts the hash of the packet it displayed.
- [[ADR-030-live-submit-protocol]] — the live zone's two acts.

## Concepts used

[[Content Security Policy]] · [[Approval packet hash]] · [[Interrupts]] · [[Batched interrupt]] · [[Hand-off]] · [[Read-back]]

## Libraries

[[lib-jinja2]]

## Config and data

`[submit] enabled` decides whether Apply can send; screenshots come from the [[Artifacts folder]] via the `artifact` filter.

## Tests

[[Test suite#test_console.py]] (pages render, forms carry the token) · [[Test suite#test_console_view.py]] (no inline `<script>` or `style=` in any template).

## Gotchas

- Without inline styles, widths are set as SVG attributes (`width="{{ w }}"` on a `rect` inside a `viewBox="0 0 100 h"`), which the CSP allows.
- The meta refresh is the only "polling", and only while a resume is running.

## Related

- [[web-app]]
- [[web-view]]
- [[web-static]]
- [[Web console]]
- [[Runbook - review and approve]]
- [[pkg-web]]
