---
type: moc
tags: [jobhunt/moc]
aliases: [Vault guide, Conventions]
---

# How to use this vault

> **Open `docs/vault/` as an Obsidian vault, start at [[Home]], and follow links.** Every note is one thing: a graph, a module, a table, a setting, a decision, a concept or a library.

## Open it

1. Install Obsidian (free) from obsidian.md.
2. **Open folder as vault** → pick `docs/vault` inside the repo.
3. Open [[Home]]. Pin it, or bookmark it (star icon), so it is one click away.

The vault is plain Markdown in the repo: it also reads fine on GitHub or in VS Code, minus the graph view and link previews. Obsidian's own settings (`.obsidian/`) are gitignored, so your layout and plugins stay yours.

## Folders

| Folder | Holds | Index |
|---|---|---|
| `00 Start` | this guide, [[Home]], [[Code MOC]] | [[Home]] |
| `01 Overview` | the product, architecture, timeline, numbers, safety, privacy | [[What jobhunt is]] |
| `02 Graphs` | one note per LangGraph graph, plus the daily run and the console | [[Graphs MOC]] |
| `03 Code` | one note per Python module, a folder per package | [[Code MOC]] |
| `04 Data and storage` | databases, tables (`tables/`), config and data files (`config/`) | [[Storage MOC]] |
| `05 Operations` | the CLI reference and runbooks | [[Operations MOC]] |
| `06 Decisions` | one note per ADR | [[Decisions MOC]] |
| `07 Learn` | one note per learning chapter, the glossary | [[Learn MOC]] |
| `08 Concepts` | LangGraph concepts (`langgraph/`) and the project's own (`project/`) | [[Concepts MOC]] |
| `09 Libraries` | one note per dependency | [[Libraries MOC]] |
| `10 Testing and tooling` | tests, fakes, live tests, scripts, spikes | [[Test suite]] |
| `11 Templates` | templates for new notes (not part of the knowledge base) | — |

## Naming

| Kind | Name pattern | Example |
|---|---|---|
| Module | package-module, hyphens, no `.py` | [[core-db]] = `src/jobhunt/core/db.py` |
| Package | `pkg-` + package | [[pkg-apply-channels]] |
| Graph | name + `(graph)` / `(subgraph)` | [[Application (graph)]] |
| Table | `table-` + SQL table name | [[table-attempts]] |
| Config / data file | `config-…`, `data-…` | [[config-settings]], [[data-facts]] |
| Decision | the ADR's file name | [[ADR-030-live-submit-protocol]] |
| Chapter | `Ch` + number + file name | [[Ch08-interrupts]] |
| Library | `lib-` + package name | [[lib-playwright]] |
| Concept | its plain name | [[Send fan-out]], [[At most once]] |

Module notes carry the real path and dotted name as **aliases**, so the quick switcher (`Ctrl+O`) finds `core/db.py` or `jobhunt.core.db` too.

## Note types and tags

Every note has a `type` in its properties and a `jobhunt/<type>` tag: `moc`, `overview`, `graph`, `package`, `module`, `storage`, `table`, `config`, `runbook`, `adr`, `chapter`, `concept`, `library`, `testing`, `script`. Click a tag in the tag pane to list every note of that kind. The `source` property names the repo file(s) a note describes; `milestone` says when it arrived (M0–M10).

## Getting around

- **Backlinks** (right sidebar): every note that mentions this one. On a concept, that is every module and chapter that uses it.
- **Graph view** (`Ctrl+G`): colour groups by folder help. Local graph on a module shows its neighbours.
- **Hover** a link to preview it; `Ctrl+click` opens it in a new tab.
- **Search** (`Ctrl+Shift+F`): e.g. `tag:#jobhunt/adr interrupt`, or `path:"03 Code" Send(`.
- **Heading links**: [[CLI reference#jobhunt approve]], [[Test suite#test_submit_flow.py]].

## Source paths

Paths in notes, like `src/jobhunt/apply/submit.py`, are relative to the repo root. Obsidian cannot open files outside the vault, so open them in your editor (VS Code: `Ctrl+P`, paste the path). The original long-form docs stay where they were: `docs/learn/`, `docs/decisions/`, `docs/walkthrough.md`, `docs/interview-prep.md`. The vault summarises and connects them.

## Keeping it current

When the code changes, update the note for that module in the same commit:

| You changed | Update |
|---|---|
| a module | its note in `03 Code` (key contents, gotchas) and, if the flow changed, the graph note |
| a graph's nodes or edges | the graph note's diagram and nodes table (`uv run jobhunt diagrams` regenerates `docs/graphs/`) |
| a table or migration | its `table-` note and [[Schema migrations]] |
| a setting | [[config-settings]] |
| a CLI command | [[CLI reference]] |
| a new decision | a new ADR in `docs/decisions/` and a note from `11 Templates/Template - ADR note` |
| a dependency | its `lib-` note and [[Libraries MOC]] |

## Privacy

The repo is public. Notes describe code, schemas and decisions, never personal data: no names, contact details, salary figures, answers from `data/facts.toml`, or the companies applied to. `data/` and `state/` are described only by their shape. The pre-commit PII guard checks these notes too ([[Pre-commit and PII guard]]).

## Related

[[Home]] · [[Code MOC]] · [[Repository layout]] · [[Glossary]] · [[Privacy model]]
