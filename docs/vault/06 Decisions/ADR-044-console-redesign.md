---
type: adr
tags: [jobhunt/adr, jobhunt/console]
source: docs/decisions/ADR-044-console-redesign.md
milestone: "after M10"
aliases: [ADR-044, "ADR 044", Console redesign decision]
---

# ADR-044: A dashboard console with its own design system, locked down by a CSP

> **Same FastAPI + Jinja2 pages, one hand-written stylesheet and one small script served locally, SVG charts from a view model, an "applied vs not" overview, Apply/Dry run buttons, and a Content-Security-Policy with no inline code.**

## Status
Accepted (refines [[ADR-040-web-console]]) · **after M10** (going live) · 2026-12-01

## Context
- The M9 console answered every pause but was plain tables. After the first live day the owner wanted one look at **what is applied and what is not**, and a modern feel — without losing any feature (each pause kind, two acts for a live send, queued decisions, the tracker's live log, safety checks).
- Still one local user, and a page that can send an application must not load code from elsewhere.

## Decision
- **Design system** in `web/static/console.css`: dark glass panels, one accent gradient, status "tones" (`.tone-ok`, `.tone-warn`, ...) through one CSS variable; system fonts only.
- **Shared macros** in `templates/_ui.html`; `base.html` is a sidebar shell with the waiting count and last run's health.
- **Overview** (`/`): tiles, an "applied vs not" ring, a log-scaled funnel, today's caps, what waits, a board. **Not applied** (`/jobs`): every kept job with no application. Counted **by job** (latest attempt); Applications lists every attempt.
- **View model** `web/view.py`: pure functions (bucket, donut, log bars, stepper) between store queries (`overview`, `not_applied`) and templates.
- **CSP** on every page: `default-src 'self'`, no inline script or style, `object-src 'none'`, `frame-ancestors 'none'`, `form-action 'self'`. Not sent on PDFs and screenshots.
- **A one-line hint under every section** (`ui.hint`), hideable; the choice kept in `localStorage`.
- **Apply from the console:** Apply (live) and Dry run on every not-applied job and ended attempt. `POST /job/start` → `driver.open_attempt` + background `driver.run_attempt` to the first pause. Apply never sends; a sent job is refused (`job_status`); it ignores daily caps like `jobhunt apply <id>`.
- **Progressive enhancement:** forms work without the script; `console.js` adds filters, search, relative times, the tracker log, a "give up" confirm, and keeps "Approve and send" disabled until both acts are done (server checks again).

## Alternatives considered
| Option | Verdict |
|---|---|
| A front-end framework (React/Vue + Vite) | Node toolchain, build step, API layer, hundreds of packages in a page that can submit |
| Same pages + CDN libraries (Tailwind, Chart.js, HTMX) | code from another site on every page; no offline use |
| **Same pages, one local stylesheet + script, server SVG** (chosen) | no build, nothing fetched, CSP-tight |

## Consequences / trade-offs
- An escaping bug in a title or subject can no longer run script; a test checks every page for inline script, style and handlers.
- No build, no Node; the stylesheet is versioned by its hash (`?v=`).
- Charts are plain SVG (hover titles, no zoom). Dark design only; animations off under "reduce motion".

## Where in the code
- [[web-app]] — CSP in `local_only`, `/job/start`
- [[web-view]] — `bucket`, `donut`, `log_width`, `overview`, `steps`
- [[web-static]] · [[web-templates]]
- [[core-applications]] — `overview`, `not_applied`, `job_status`
- [[apply-driver]] — `open_attempt`, `run_attempt`
- [[Test suite#test_console_view.py]] · [[Test suite#test_console.py]]

## Concepts
- [[Content Security Policy]] · [[Application stages]] · [[Permission in context]]

## Related ADRs
- [[ADR-040-web-console]] · [[ADR-030-live-submit-protocol]] · [[ADR-039-daily-runner]]

## Related
- [[Decisions MOC]]
- [[Ch16-serving-graphs]]
- [[Web console]]
- [[Runbook - console]]
