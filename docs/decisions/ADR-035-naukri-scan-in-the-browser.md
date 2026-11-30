# ADR-035: Naukri is searched in your logged-in Chrome, as a long node with an idle timeout

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M7

## Context
Naukri is the plan's second channel (~5 applications a day). It has no public
jobs API, and its pages answer a real, logged-in browser only; the old
pipeline read its search pages through your automation Chrome over CDP
(`jh/naukri.py: scan`). Discover (M1) is built for HTTP fetchers: many short
tasks in one `Send` fan-out, each with a 180 s `TimeoutPolicy` and a retry
policy for transient HTTP errors. A Naukri scan is one long browser session:
a dozen search pages and dozens of postings with human-paced pauses, 10-40
minutes, and a login page or a bot check is not transient.

The M7 live read (read-only, in that Chrome) found that the old card parser
still works on today's pages, and found two old bugs: ages like "3+ weeks
ago" were never read (so stale postings got through), and an expired posting
redirects to a search page, which was read as its description.

## Options considered
1. **A separate `jobhunt naukri scan` command** outside the graphs, like the old repo.
2. **Naukri as an HTTP source** (its internal JSON endpoints). Undocumented, and it refuses non-browser clients.
3. **A "site" source inside discover**, sent to its own node with its own limits.

## Decision
Option 3.
- `Source.kind = "site"` (`site:naukri`), planned only when `[naukri] enabled`;
  `dispatch` sends it to a new node **`scan_site`** in the same fan-out as the
  HTTP fetches, so one `discover` run covers everything and `collect` waits for all.
- `scan_site` has **`TimeoutPolicy(run_timeout=scan_max_minutes, idle_timeout=scan_idle_seconds, refresh_on="heartbeat")`**
  and calls `runtime.heartbeat()` after every page that loads: a long healthy
  scan runs on, a hung page stops it. `RetryPolicy(max_attempts=1)`; the
  existing error handler records a failure as data. Progress goes out through
  `runtime.stream_writer` (`stream_mode="custom"`), which the CLI prints.
- Always **your automation Chrome** (`browser.page(attach=True)`), whatever
  `[browser] mode` says; our own tab, closed after; behind the same lock.
- **Polite and bounded:** search URLs from your keywords x cities with Naukri's
  own freshness filter (`jobAge`), rotated daily, `pages_per_run`, random pauses
  between pages and postings, at most `max_new_per_run` postings opened.
- **A new posting is saved only with its full description** (opened and read);
  over the cap it waits for the next run. Triage judges a job once, and in the
  live run most snippet-only postings fell under the keyword-score floor
  (3 of 23 qualified on snippets; 7 of 10 with full descriptions).
- Each search page's postings are saved before the next page, so a scan
  stopped by a login page, a bot check or the idle timeout keeps what it read.
  A login page or bot check stops the scan with the reason on the source's
  record (you deal with it in that Chrome; nothing here logs in or solves it).

## Consequences
- `jobhunt discover` reads Naukri when it is on; `--no-sites` or `--only` choose.
- The scan holds the browser lock for its whole duration: an application run
  started meanwhile waits up to `[browser] lock_timeout_seconds`.
- The old scheduled task drives the same Chrome: it must be off before
  `[naukri] enabled = true`.

## Links
- https://docs.langchain.com/oss/python/langgraph/streaming (custom stream mode)
- `src/jobhunt/discover/sources/naukri.py`, `src/jobhunt/discover/nodes.py` (`scan_site`), `src/jobhunt/discover/graph.py` (`site_timeout`)
- `tests/test_naukri_source.py`, `tests/naukri_site.py`, `tests/fixtures/naukri_search.html`
- ADR-012 (fan-out failures), ADR-028 (browser layer)
