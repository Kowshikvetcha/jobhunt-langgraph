# ADR-044: A dashboard console with its own design system, locked down by a CSP

- **Status:** accepted (refines ADR-040)
- **Date:** 2026-12-01
- **Milestone:** after M10 (going live)

## Context
The M9 console (ADR-040) answered every pause, but it was a set of plain
tables. After the first live day you wanted one look at **what is applied and
what is not**, and a console that looks and feels modern. Every feature had to
stay: each pause kind, the two acts before a live send, queued decisions, the
tracker's live log, the safety checks.

Two constraints from ADR-040 still hold: one local user, and a page that can
send an application must not load code from anywhere else.

## Options considered
1. **A front-end framework** (React/Vue + a chart library, built with Vite).
   The richest UI, but a Node toolchain and a build step in a Python project,
   an API layer to write, and hundreds of third-party packages in a page that
   can approve a live submit.
2. **The same pages plus CDN libraries** (Tailwind, Chart.js, HTMX from a CDN).
   Quick, but every page would run code from another site, and the console
   would not work offline.
3. **The same FastAPI + Jinja2 pages, with one hand-written stylesheet and one
   small script served by the console itself**; charts drawn as SVG on the
   server from numbers a small view model computes.

## Decision
Option 3.
- **Design system** in `web/static/console.css`: dark glass panels over a slow
  aurora, one accent gradient (cyan → violet), status colours as "tones"
  (`.tone-ok`, `.tone-warn`, ...) that every component reads through one CSS
  variable. System fonts only (Segoe UI Variable, Cascadia Code on Windows).
- **Shared macros** in `templates/_ui.html` (icon sprite, chips, bars, fit
  score, times); `base.html` is a sidebar shell with the count of what waits
  for you and the last run's health on every page.
- **Overview** (`/`): five tiles, an "applied vs not" ring, a log-scaled
  funnel, today's caps, what waits for you, and a board of not-applied / sent /
  recently ended. **Not applied** (`/jobs`): every job triage kept that has no
  application yet. Counting is **by job** (its latest attempt), so a job tried
  twice counts once; the Applications page still lists every attempt.
- **View model** in `web/view.py`: pure functions (bucket, donut, log bars,
  stepper) between the store queries (`ApplicationStore.overview`,
  `not_applied`) and the templates.
- **Content-Security-Policy** on every page: `default-src 'self'`, no inline
  script or style, `object-src 'none'`, `frame-ancestors 'none'`,
  `form-action 'self'`. The tracker's script moved out of the page into
  `console.js`. Not sent on PDFs and screenshots (the browser's own viewer).
- **A one-line explanation under every section** (`ui.hint`, added after you
  said you couldn't tell what each section does): what it shows and what to do
  there, in plain words. An "Explanations" switch in the sidebar hides them;
  the choice is remembered in the browser (`localStorage`, nothing on the server).
- **Apply from the console** (asked for after the redesign: a qualified job had
  no button). Every job on the Not applied page, and every attempt that ended
  without sending, has **Apply** (a live attempt) and **Dry run**. `POST
  /job/start` creates the row (`driver.open_attempt`), shows it at once, and
  runs its thread in the background (`driver.run_attempt`) to its first pause.
  Apply never sends: a live attempt stops at the approval, where sending still
  needs "send it", the company's name and `[submit] enabled` (ADR-030). A job
  already sent is refused (`ApplicationStore.job_status`); a job with an
  attempt in progress opens that one. It ignores the daily caps, like
  `jobhunt apply <id>`: the caps limit what the run starts unattended.
- **Progressive enhancement**: forms post and links work without the script;
  it adds filters, search, relative times, the tracker's log, a confirm on
  "give up", and keeps "Approve and send" disabled until "send it" is ticked
  and the company is typed (the server still checks both, ADR-040).

## Consequences
- An escaping bug in a job title or mail subject can no longer run script: the
  policy refuses inline code even if it reached the page. A test checks every
  page for inline script, style and event handlers.
- No build step, no Node, nothing fetched from the internet; the stylesheet is
  versioned by its hash (`?v=`) so a change reaches the browser at once.
- Charts are plain SVG: hover titles, no zoom or tooltips library. Enough for
  one user's counts; a real analytics view would need more.
- The design is dark only.
- Animations are decorative and switched off under "reduce motion".

## Links
- `src/jobhunt/web/app.py`, `view.py`, `static/console.css`, `static/console.js`, `templates/`
- `tests/test_console_view.py`, `tests/test_console.py`
- https://developer.mozilla.org/docs/Web/HTTP/CSP
- ADR-040 (the console), ADR-030 (live submit)
