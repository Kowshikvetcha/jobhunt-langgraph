---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/config]
source: src/jobhunt/core/setup.py
milestone: M0
aliases: [core/setup.py, jobhunt.core.setup, init_project, InitReport, jobhunt init]
---

# core/setup.py

> **`jobhunt init` for a fresh clone: creates `data/` and `state/`, and copies starter files from `samples/` and `.env.example`, never overwriting anything.**

## Purpose

A new clone has no personal files (they are gitignored, [[ADR-006-personal-data]]). This module creates the folders and starter copies the rest of the project expects, so `jobhunt doctor` has something to check and every graph has an input file to read. It is safe to run any number of times.

## Where it sits

- **Called by:** [[cli]] `init` (`init_project(project_root())`).
- **Calls:** nothing in the project (`shutil`, `pathlib`).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `InitReport` | dataclass | `created` and `kept` (relative paths) |
| `_private_values_template(example)` | function | the example's comment and blank lines only: any uncommented value line is dropped, so nothing needs deleting |
| `init_project(root)` | function | creates or keeps each target (table below) and returns the report |

| Target | From |
|---|---|
| `data/`, `state/` | created |
| `.env` | copy of `.env.example` ([[env-file]]) |
| `data/private_values.txt` | comments of `samples/private_values.example.txt` ([[data-private-values]]) |
| `data/boards.json` | `samples/boards.example.json` ([[data-boards]]) |
| `data/profile.md` | `samples/profile.example.md` ([[data-profile]]) |
| `data/facts.toml` | `samples/facts.example.toml` ([[data-facts]]) |
| `data/resume_source.md` | `samples/resume.example.md` ([[data-resume-source]]) |
| `data/projects.json` | `samples/projects.example.json` ([[data-projects]]) |

## How it works

For each target: if it exists, add it to `kept`; else, if its source exists, create it and add it to `created`. The CLI prints both lists and the next steps (API key in `.env`, private values, boards, then `doctor`).

## Design decisions

- [[ADR-006-personal-data]] — personal files live in gitignored `data/`; public `samples/` are fictional.

## Concepts used

[[Privacy model]] · [[Facts file]]

## Libraries

[[lib-python-stdlib]] (`shutil`, `pathlib`, `dataclasses`)

## Config and data

[[data-folder]] · [[samples-folder]] · [[env-file]] and the data notes in the table.

## Tests

[[Test suite#test_setup.py]] — creates folders and starter files (and the starters load: private values, profile, résumé, projects, facts, boards); never overwrites.

## Gotchas

- `private_values.txt` starts with **no** values: the starter keeps only the example's section comments, so a fictional value is never mistaken for yours.
- The starter `profile.md`, `facts.toml` and résumé are the fictional sample candidate: replace them before a real run.

## Related

- [[cli]]
- [[Runbook - first-time setup]]
- [[CLI reference#jobhunt init]]
- [[data-folder]]
- [[samples-folder]]
- [[pkg-core]]
