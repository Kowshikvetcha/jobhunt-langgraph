---
type: config
tags: [jobhunt/config, jobhunt/discover]
source: src/jobhunt/discover/registry.py, samples/boards.example.json
milestone: M1
aliases: [boards.json, data/boards.json]
---

# data-boards

> **`data/boards.json` — the curated ATS job boards the discover graph sweeps.**

Template: `samples/boards.example.json` (public boards of well-known companies, used as examples).

## Schema

A JSON object: ATS name → list of board names (the company slug in its public board URL).

| Key | Board URL the slug comes from |
|---|---|
| `greenhouse` | `boards.greenhouse.io/<name>` |
| `lever` | `jobs.lever.co/<name>` |
| `ashby` | `jobs.ashbyhq.com/<name>` |
| `workable` | `apply.workable.com/<name>` |
| `smartrecruiters` | `careers.smartrecruiters.com/<name>` |
| `recruitee` | `<name>.recruitee.com` |
| `breezy` | `<name>.breezy.hr` |
| keys starting with `_` | comments, ignored |

## How it is used

- `load_boards_file()` in [[discover-registry]] validates it: not JSON, not an object of string lists, or an **unknown ATS name** (a typo like "greenhose") raises `BoardsFileError` instead of silently sweeping nothing. Missing file → `{}`.
- `JobsRepo.sync_curated()` ([[core-jobs]]) makes the `curated` rows of [[table-boards]] match the file on each discover run ([[discover-nodes]]).
- Boards **discovered** from links in job descriptions are added to [[table-boards]] only — this file is never written by the program ([[Board registry]], [[ADR-013-board-registry]]).
- `jobhunt doctor` counts its boards; `jobhunt boards` lists curated + discovered with health.

## Related

- [[table-boards]]
- [[Board registry]]
- [[discover-registry]]
- [[Discover (graph)]]
- [[ADR-013-board-registry]]
- [[data-folder]]
