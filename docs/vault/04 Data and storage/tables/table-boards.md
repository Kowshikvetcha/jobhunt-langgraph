---
type: table
tags: [jobhunt/table, jobhunt/discover]
source: src/jobhunt/core/db.py
milestone: M1
aliases: [boards]
---

# table-boards

> **The board registry: ATS job boards to sweep — curated from `data/boards.json` or discovered from links in job descriptions.**

Added by migration **2** (M1) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `ats` | TEXT NOT NULL | greenhouse, lever, ashby, workable, smartrecruiters, recruitee, breezy |
| `token` | TEXT NOT NULL | board slug as used in URLs (SmartRecruiters keeps case) |
| `token_norm` | TEXT NOT NULL | lower-case, for de-duplication |
| `origin` | TEXT, CHECK `curated` / `discovered` | from [[data-boards]] or found in a JD |
| `status` | TEXT, CHECK `active` / `rejected` | swept, or a failed candidate |
| `found_in` | TEXT | job id whose text linked to it (discovered) |
| `added_at` | TEXT NOT NULL | first registered |
| `last_checked` | TEXT | last fetch |
| `last_status` | TEXT | ok / empty / not_found / error |
| `fail_streak` | INTEGER NOT NULL default 0 | consecutive not_found / error results |

## Keys

- **PK `(ats, token_norm)`** — one board per ATS regardless of letter case.

## Who reads / writes

- **Writes:** [[core-jobs]] — `sync_curated()` makes curated rows match `data/boards.json`; `record_round()` refreshes `last_checked` / `last_status`, resets `fail_streak` on ok/empty and increments it otherwise, inserts probed candidates as `active` (ok with jobs) or `rejected` (empty / not_found), and rejects a *discovered* board whose `not_found` streak reaches the limit (curated boards are never auto-rejected). Called from [[discover-registry]] and [[discover-nodes]].
- **Reads:** `active_boards()` (what to sweep), `known_board_keys(reject_retry_days)` (a rejected candidate is probed again after `[discover] reject_retry_days`), `boards_overview()` for `jobhunt boards` ([[cli]]).

## Related

- [[Board registry]]
- [[ADR-013-board-registry]]
- [[data-boards]]
- [[discover-registry]]
- [[table-source_runs]]
- [[Source health]]
- [[CLI reference#jobhunt boards]]
