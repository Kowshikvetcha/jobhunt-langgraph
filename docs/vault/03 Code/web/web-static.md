---
type: module
tags: [jobhunt/module, jobhunt/web, jobhunt/console]
source: src/jobhunt/web/static/
milestone: M9
aliases: [web/static, console.css, console.js, favicon.svg]
---

# web/static/

> **The console's one stylesheet, one script and its icon, served by the console itself: no CDN, no build step, nothing inline.**

## Purpose

Everything the [[web-templates]] need to look and behave like the [[Web console]]. The page's [[Content Security Policy]] allows only `'self'`, so fonts, scripts and styles are never fetched from another site, and templates carry no `style=""` or inline `<script>`. Each file is linked with `?v=<hash>` from `asset_version()` in [[web-app]], so the browser re-fetches only when the file changes.

## Where it sits

- **Served by:** [[web-app]] (`app.mount("/static", StaticFiles(...))`).
- **Linked from:** `base.html` in [[web-templates]].

## Key contents

| File | Size | What it does |
|---|---|---|
| `console.css` | ~555 lines | the design system: tokens, tones, layout, every component |
| `console.js` | ~213 lines | progressive enhancement: filters, relative times, live tracker log, guards |
| `favicon.svg` | tiny | 32×32 rounded square with an accent gradient and a lightning bolt |

### console.css sections

Tokens on `:root` (dark colour scheme, panel colours, fonts Segoe UI Variable and Cascadia Code) · **tones** (`.tone-ok`, `.tone-warn`, `.tone-bad`, `.tone-cyan`, `.tone-violet`… each sets `--tone`, which components read) · background aurora with a drifting grid · shell and sidebar · headers and status pulse · glass panels · hints (hidden under `body.hints-off`) · KPI tiles · chips and badges (blinking LIVE badge) · tables · controls and buttons · flash messages · donut · funnel · meters · fit bar · board lanes · stepper · question forms · approval packet (diff add/delete, key-value lists, screenshot, check ok/bad) · live zone · timeline · terminal · filters, search and "no match" · stage chips · spinner and reveal · responsive breakpoints at 1180 px and 860 px · `prefers-reduced-motion` turns animation off.

### console.js functions

| Function | Hook | What it does |
|---|---|---|
| `ago` / `relTimes` | `time.rel[datetime]` | "5 min ago", "3 h ago"; full local time as tooltip |
| `filters` | `[data-filterable]`, `.filter[data-filter]`, `input[data-search]` | filter rows by bucket and text; remembers `?show=` / `?q=` in the URL |
| `tracker` | the Track button | `EventSource` on `/track/stream`; prints fetched / screened / sorted_one / done / error lines; reloads on `end` |
| `liveGate` | `form[data-live]` | keeps "Approve and send" disabled until "send it" is ticked and the company typed (the server checks again) |
| `submitOnce` | `form[data-once]` | locks buttons after the first submit, so a double click starts one attempt |
| `confirmations` | `[data-confirm]` | a confirm dialog before destructive buttons |
| `copies` | `[data-copy]` | copy text to the clipboard |
| `hintToggle` | `[data-hint-toggle]` | explanations on/off, remembered in `localStorage` (`jobhunt.hints`) |
| `slashFocusesSearch` | `/` key | focuses the search box |

## How it works

The script is one strict-mode IIFE run with `defer`. Every page works without it: forms post and links link. It only adds conveniences and guards that the server enforces anyway.

## Design decisions

- [[ADR-044-console-redesign]] — one stylesheet, one script, tones, no CDN, dark theme.
- [[ADR-040-web-console]] — the live gate mirrors the server's two-act check.

## Concepts used

[[Content Security Policy]] · [[Custom stream]] · [[Stream modes]]

## Libraries

None: plain CSS and browser JavaScript. Served by [[lib-fastapi]] `StaticFiles`.

## Config and data

None.

## Tests

[[Test suite#test_console.py]] (static files served, asset version in links) · [[Test suite#test_console_view.py]] (templates rely on these files instead of inline code).

## Gotchas

- `liveGate` is a convenience only. The server refuses a live approval without both acts, whatever the script does.
- Tones are classes, not inline colours, because the CSP forbids `style=""`.

## Related

- [[web-templates]]
- [[web-app]]
- [[Web console]]
- [[Content Security Policy]]
- [[pkg-web]]
