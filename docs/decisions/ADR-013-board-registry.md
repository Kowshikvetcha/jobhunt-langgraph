# ADR-013: Board registry: curated boards in a file, discovered boards in the database

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M1

## Context
The old system kept curated boards in `data/boards.json` and discovered boards
in `data/boards_discovered.json`, a second JSON file rewritten by code. Boards
also go stale: companies switch ATS, and tokens change.

## Options considered
1. **Two JSON files**, as before. Code rewriting a file the user also edits invites conflicts, and there is no health history.
2. **Everything in the database**, edited only through CLI commands. You lose the easy "edit a list" experience.
3. **Curated list in a file you edit; the registry in the database.** Each run syncs the file into the `boards` table. Discovered boards, rejections and health live only in the database.

## Decision
Option 3.
- `data/boards.json` (gitignored) is the curated list. `jobhunt init` creates it from `samples/boards.example.json`. A typo in an ATS name is an error, not a silent skip.
- **Discovery:** board links in job descriptions first seen in this run are candidates, up to `max_probe` (25) per run. A candidate is **verified only by ≥ 1 real posting**, never by a status code alone (ported rule). An empty or 404 candidate is rejected and probed again after `reject_retry_days` (30). A candidate that errored is simply probed again next run.
- **Retirement:** a *discovered* board that answers 404 three runs in a row is rejected automatically. A *curated* board is never changed automatically; its failure streak is shown by `jobhunt boards` for you to decide.

## Consequences
- The user's 94 curated boards and the 17 boards the old system had verified were imported into `data/boards.json` (gitignored), so the first run swept 111 boards.
- Discovery confirms that a board exists, not that it is relevant. Relevance filtering is triage's job (M2).

## Links
- `src/jobhunt/discover/registry.py`, `src/jobhunt/core/jobs.py` (`sync_curated`, `record_round`)
- `tests/test_jobs_repo.py`
