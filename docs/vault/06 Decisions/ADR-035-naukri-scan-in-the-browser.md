---
type: adr
tags: [jobhunt/adr, jobhunt/naukri, jobhunt/discover]
source: docs/decisions/ADR-035-naukri-scan-in-the-browser.md
milestone: M7
aliases: [ADR-035, "ADR 035", Naukri scan decision]
---

# ADR-035: Naukri is searched in your logged-in Chrome, as a long node with an idle timeout

> **A "site" source (`site:naukri`) inside discover, sent by the same fan-out to its own `scan_site` node with `TimeoutPolicy(run_timeout, idle_timeout, refresh_on="heartbeat")`; always the attached automation Chrome; a posting saved only with its full description.**

## Status
Accepted · **M7** · 2026-11-30

## Context
- Naukri has no public jobs API and answers only a real, logged-in browser; the old pipeline read its search pages over CDP.
- Discover is built for short HTTP tasks (180 s timeout, transient-HTTP retries). A Naukri scan is one 10–40 minute browser session; a login page or bot check is not transient.
- A read-only live read found the old card parser still works, but ages like "3+ weeks ago" were never read and an expired posting redirects to a search page that was read as its description.

## Decision
- **Option 3:** `Source.kind = "site"`, planned only when `[naukri] enabled`; `dispatch` sends it to `scan_site` in the same fan-out as HTTP fetches, so `collect` waits for all.
- `scan_site`: `TimeoutPolicy(run_timeout=scan_max_minutes, idle_timeout=scan_idle_seconds, refresh_on="heartbeat")`, `runtime.heartbeat()` after each loaded page; `RetryPolicy(max_attempts=1)`; the existing error handler records failures. Progress via `runtime.stream_writer` (custom stream), printed by the CLI.
- Always `browser.page(attach=True)`, own tab, same lock.
- **Polite and bounded:** keyword × city search URLs with Naukri's freshness filter, rotated daily, `pages_per_run`, random pauses, at most `max_new_per_run` postings opened.
- **A new posting is saved only with its full description** (on snippets 3 of 23 qualified; with full text 7 of 10).
- Each search page's postings are saved before the next, so a stopped scan keeps its work. Login page or bot check → stop with the reason on the source's record; nothing logs in or solves it.

## Alternatives considered
| Option | Verdict |
|---|---|
| A separate `naukri scan` command outside the graphs | as before; a second path |
| Naukri's internal JSON endpoints as an HTTP source | undocumented; refuses non-browser clients |
| **A site source inside discover, own node and limits** (chosen) | one discover run covers everything |

## Consequences / trade-offs
- `jobhunt discover` reads Naukri when on; `--no-sites` / `--only` choose.
- The scan holds the browser lock throughout; an application run meanwhile waits up to `lock_timeout_seconds`.
- The old scheduled task drives the same Chrome: it must be off first.

## Where in the code
- [[discover-sources-naukri]] — `scan`, `parse_cards`, `open_posting`, `job_page`
- [[discover-nodes]] — `dispatch`, `scan_site`
- [[discover-graph]] — `site_timeout`, `SITE_RETRY`
- [[Test suite#test_naukri_source.py]]

## Concepts
- [[Idle timeout and heartbeat]] · [[Custom stream]] · [[Send fan-out]]
- [[Launch vs attach]] · [[Error handlers]] · [[Source health]]

## Related ADRs
- [[ADR-012-fan-out-failures]] · [[ADR-028-browser-layer]] · [[ADR-036-naukri-apply-after-approval]]

## Related
- [[Decisions MOC]]
- [[Ch04-reliability]]
- [[Ch12-browser-nodes]]
- [[Discover (graph)]]
