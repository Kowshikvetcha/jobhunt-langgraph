---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/discover]
source: src/jobhunt/discover/registry.py, src/jobhunt/core/jobs.py
milestone: M1
aliases: [boards.json, curated boards, discovered boards, find_candidates, sync_curated]
---
# Board registry

> **In one sentence:** the ATS boards to sweep are a curated list in a file you edit plus a registry in the database, where discovered boards, rejections and health live.

## Why it matters here
Code rewriting a file you also edit invites conflicts, and boards go stale as companies switch ATS. The split keeps editing easy and history in SQL ([[ADR-013-board-registry]]).

## How jobhunt uses it
- `data/boards.json` (gitignored, created from `samples/boards.example.json` by `jobhunt init`): `{"greenhouse": [...], "lever": [...], ...}` ([[data-boards]]). `load_boards_file` rejects unknown ATS names.
- Each run syncs it into [[table-boards]] (`JobsRepo.sync_curated`, [[core-jobs]]); `registry.plan` builds the sources, `interleave` orders them round-robin by ATS ([[discover-registry]]).
- **Discovery:** `find_candidates` takes board links from job descriptions first seen this run (up to `max_probe`, 25); `collect` probes them in round 1. A candidate is verified only by ≥ 1 real posting; an empty or 404 one is retried after `reject_retry_days` (30).
- **Retirement:** a *discovered* board missing 3 runs in a row (`RETIRE_AFTER_NOT_FOUND`) is rejected; a *curated* one is never changed automatically ([[Source health]]).

## The shape
```text
boards.json ──sync──> boards (curated) ─┐
JD links ──find_candidates──> probe ──> boards (discovered) ──3 × 404──> rejected
```

## Gotchas
- Discovery proves a board exists, not that it is relevant: filtering by fit is triage's job.

## Learn more
[[Ch03-parallelism]] · [[Ch04-reliability]] · [[ADR-013-board-registry]] · [[Test suite#test_jobs_repo.py]]

## Related
[[Source health]] · [[Discover (graph)]] · [[table-boards]] · [[CLI reference#jobhunt boards]]
