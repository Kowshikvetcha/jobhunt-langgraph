---
type: adr
tags: [jobhunt/adr, jobhunt/discover]
source: docs/decisions/ADR-013-board-registry.md
milestone: M1
aliases: [ADR-013, "ADR 013", Board registry decision]
---

# ADR-013: Board registry — curated boards in a file, discovered boards in the database

> **You edit `data/boards.json`; each run syncs it into the `boards` table; discovered boards, rejections and health live only in the DB, and a candidate is verified only by at least one real posting.**

## Status
Accepted · **M1** · 2026-11-29

## Context
- The old system kept curated boards in one JSON file and discovered boards in a second JSON file rewritten by code.
- Boards go stale: companies switch ATS, tokens change.

## Decision
- **Curated list:** `data/boards.json` (gitignored), created by `jobhunt init` from `samples/boards.example.json`. A typo in an ATS name is an error, not a silent skip.
- **Discovery:** board links in JDs first seen this run become candidates, up to `max_probe` (25) per run. A candidate is **verified only by ≥ 1 real posting**, never by a status code alone (ported rule). Empty or 404 → rejected, probed again after `reject_retry_days` (30). Errored → simply probed again next run.
- **Retirement:** a *discovered* board answering 404 three runs in a row is rejected automatically; a *curated* board is never changed automatically — its failure streak is shown by `jobhunt boards`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Two JSON files (as before) | code rewriting a file you also edit invites conflicts; no health history |
| Everything in the DB, edited via CLI | loses the easy "edit a list" experience |
| **File you edit + registry in the DB** (chosen) | each run syncs the file into `boards`; discovery and health in the DB |

## Consequences / trade-offs
- The owner's curated boards plus those the old system had verified were imported into `data/boards.json`, so the first run swept ~111 boards.
- Discovery confirms that a board *exists*, not that it is *relevant* — relevance is triage's job (M2).

## Where in the code
- [[discover-registry]] — planning sources, `interleave`, `find_candidates`
- [[core-jobs]] — `sync_curated`, `record_round` (streaks, retirement)
- [[discover-nodes]] — `collect` puts candidates into the second fan-out round
- [[table-boards]] · [[data-boards]]
- [[Test suite#test_jobs_repo.py]]

## Concepts
- [[Board registry]] — the idea
- [[Source health]] — failure streaks
- [[Send fan-out]] — the bounded second round over candidates

## Related ADRs
- [[ADR-012-fan-out-failures]] — where the health records come from
- [[ADR-014-rules-first-llm-facts]] — relevance comes later

## Related
- [[Decisions MOC]]
- [[Ch03-parallelism]]
- [[Ch04-reliability]]
- [[Discover (graph)]]
- [[CLI reference#jobhunt boards]]
