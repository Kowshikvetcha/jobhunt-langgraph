---
type: module
tags: [jobhunt/module, jobhunt/discover, jobhunt/browser]
source: src/jobhunt/discover/sources/naukri.py
milestone: M7
aliases: [discover/sources/naukri.py, jobhunt.discover.sources.naukri, naukri scan, job_page, parse_cards]
---
# discover-sources-naukri

> Naukri as a discover source: its search pages read slowly in your logged-in automation Chrome, cards parsed into postings, and a posting opened only to read its full description. Also the shared "what does this posting page offer?" reader used by the Naukri apply channel.

## Purpose
Naukri has no public jobs API and answers only a real, logged-in browser, so this source is not an
HTTP fetcher: it drives a Playwright `page` in **our own tab** of your automation Chrome (attach mode,
[[core-browser]]). Ported from the old repo's Naukri module with two fixes found in M7's read-only live
check: ages in weeks/months ("3+ weeks ago") were not read, and an expired posting redirects to a
search page that used to be read as its description ([[ADR-035-naukri-scan-in-the-browser]]).

## Where it sits
- `scan` is called by the `scan_site` node in [[discover-nodes]], which hands in callables for the database, heartbeats and progress, so this module **knows nothing of LangGraph**.
- `job_page`, `APPLY`, `SETTLE_MS`, `body_text` are reused by [[apply-channels-naukri]]; `open_posting`, `job_id_from_url` by [[apply-nodes]]; `job_id_from_url` by [[apply-submit]] ([[ADR-036-naukri-apply-after-approval]]).
- `search_urls` is used by `jobhunt doctor` ([[cli]]) to count search pages.

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `HOME`, `JOB_ID_RE`, `SETTLE_MS` (2500), `MIN_JD` (300), `JD_MAX` (9000), `MAX_PAGE_ERRORS` (3) | consts | site root, job id in URL, client-side render wait, "a description shorter than this is a snippet", JD cap, failed loads in a row before stopping |
| `slug`, `search_urls(cfg)` | functions | your `search_urls`, or one page per keyword x city with `experience` and `jobAge=max_age_days` filters |
| `rotate(urls, day)` | function | start at a different page each day so every page gets its turn when `pages_per_run` < pages |
| `job_id_from_url`, `is_naukri_url` | functions | id from a posting URL; is this a Naukri URL |
| `parse_age_days(text)` | function | "Just now"/"5 hours ago" → 0, "3 days ago" → 3, "3+ weeks ago" → 21, "1 month ago" → 30, else `None` |
| `page_problem(url, text)` | function | "" or why to stop: bot check (captcha) or login page |
| `Card`, `_CardParser` | dataclass, `HTMLParser` | stdlib card parser: a card is a `.srp-jobtuple-wrapper`/`.cust-job-tuple` element, fields found by tag + class |
| `parse_cards(html, today)` | function | cards with a job id and a title only (never invented); adds `id` `naukri:<id>`, `age_days`, `posted_at` date |
| `describe(card, jd)` | function | the text triage reads: description (or snippet) + experience band ("yrs" → "years"), salary unless "not disclosed", skill tags |
| `posting(card, jd)` | function | card → `Posting` with `ats="naukri"`, `ats_job_id` = Naukri id |
| `JD_SELECTORS`, `APPLY`, `COMPANY_SITE`, `APPLIED` | consts | CSS selectors on a posting page |
| `_visible`, `body_text` | helpers | is any of the first 4 matches visible; page text (10 s timeout, "" on error) |
| `job_page(page, job_id)` | async function | `{"state": apply / company_site / applied / closed / unknown, "problem": ...}`; job id missing from the URL → `closed` (expired postings redirect) |
| `read_jd(page)`, `open_posting(page, url, job_id)` | async functions | first selector with > 120 chars of text; open, settle, read state and JD |
| `ScanStats` | dataclass | `pages`, `cards`, `stale`, `opened`, `closed`, `deferred`, `seen`, `new`, `errors`, `stopped` |
| `scan(page, cfg, lengths=, save=, beat=, progress=, sleep=, rng=, today=)` | async function | the whole scan (below) |

## How it works
```mermaid
flowchart TD
    U["search_urls -> rotate by day -> first pages_per_run"] --> G["goto page, wait SETTLE_MS"]
    G -- "load error x3 / browser gone" --> STOP["stopped"]
    G --> B["beat()"] --> PP{"page_problem?"}
    PP -- "login / captcha" --> STOP
    PP -- no --> C["parse_cards, dedupe, keep fresh (age <= max_age_days)"]
    C --> K["lengths(ids): known with JD >= MIN_JD -> refresh"]
    K --> N["new: open_posting up to max_new_per_run, beat() each"]
    N --> S["save(batch) per page, progress(...)"]
    S --> G
```
- Random pauses between pages and postings (`page_delay_seconds`, `job_delay_seconds`): human pace.
- A **new posting is saved only with its full description**; one over the cap, or with no description read, is `deferred` to the next run.
- Each page's postings are saved before the next page, so a stopped scan keeps what it found.
- `sleep`, `rng` and `today` are injectable so tests run instantly and deterministically.

## Design decisions
- [[ADR-035-naukri-scan-in-the-browser]] — a "site" source inside discover, idle timeout + heartbeats, polite and bounded, full descriptions only.
- [[ADR-036-naukri-apply-after-approval]] — the apply side reuses `job_page`.
- [[ADR-028-browser-layer]] — `browser.page(attach=True)`, one lock.

## Concepts used
[[Idle timeout and heartbeat]] · [[Custom stream]] · [[Launch vs attach]] · [[Dependency injection]] · [[Fail closed]]

## Libraries
[[lib-playwright]] · [[lib-chrome-cdp]] · [[lib-python-stdlib]] (`html.parser`, `random`, `datetime`).

## Config and data
`[naukri]` in [[config-settings]] / [[data-preferences]]: `enabled`, `keywords`, `cities`, `experience`, `search_urls`, `max_age_days`, `pages_per_run`, `max_new_per_run`, `page_delay_seconds`, `job_delay_seconds`, `scan_idle_seconds`, `scan_max_minutes`. Writes [[table-jobs]] / [[table-job_texts]] through the node.

## Tests
[[Test suite#test_naukri_source.py]] (cards, ages, rotation, login walls, idle timeout, saved only with description) · [[Test suite#test_naukri_flow.py]] (apply side) · fixtures `tests/fixtures/naukri_search.html`, `tests/naukri_site.py` ([[Test fakes and fixtures]]).

## Gotchas
- `# LEARN:` the page and database are reached through callables handed in by the node; `beat()` after every loaded page feeds the node's idle timeout ([[Ch04-reliability]]).
- Triage judges a job once, so a job saved with only its two-line card snippet would be judged on that snippet for good; in the M7 live run most snippet-only jobs fell under the keyword-score floor.
- A login page or bot check is never solved here: the scan stops with the reason, and you deal with it in that Chrome.

## Related
[[pkg-discover-sources]] · [[discover-nodes]] · [[discover-graph]] · [[apply-channels-naukri]] · [[core-browser]] · [[ADR-035-naukri-scan-in-the-browser]] · [[Ch12-browser-nodes]]
