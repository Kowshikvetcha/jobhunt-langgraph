---
type: module
tags: [jobhunt/module, jobhunt/tailor]
source: src/jobhunt/tailor/nodes.py
milestone: M5
aliases: [tailor/nodes.py, jobhunt.tailor.nodes, load_master, rewrite, check, compose, render, file_stem]
---

# tailor-nodes

> **The five nodes of the tailor loop and its routers: load and rank, rewrite (optimizer), check (evaluator), compose (repair), render (files).**

## Purpose

One LLM writes (`rewrite`, role `smart`), an evaluator grades (`check`: rules in code, then role `judge`), and a conditional edge sends findings back until the draft passes or the round budget is spent. What still fails at the end is reverted to your wording rather than shipped.

## Where it sits

Wired by [[tailor-graph]]; state [[tailor-state]]. Calls [[tailor-resume]] (master text, masking, parse/render), [[tailor-select]] (keywords, projects, stack line, coverage), [[tailor-checks]] (rules, repair, baseline), [[tailor-prompts]] (messages, schemas), [[tailor-render]] (HTML/PDF), [[answers-facts]] (name for the file), [[triage-prompts]] (`trim_jd`), [[core-triage-store]] (JD text), [[core-budget]], [[core-models]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `_jd` | helper | the stored job description |
| `load_master` | node (async) | master text → masked view (missing → `tailored.status = "missing"`, bad shape → `"invalid"`); keywords, vocabulary, projects, stack line, coverage before; `fallback` reason; `round = 0`; `max_rounds` fixed from settings |
| `route_after_load` | router | `tailored` present → END; `fallback` → `compose`; else `rewrite` |
| `_draft_from(out)` | helper | the model's `Draft` with ids `summary`, `r1.d1`, … and de-duplicated sources |
| `rewrite` | node (async) | `rewrite_messages` (from round 2: previous draft + findings) → structured `Draft`; budget or unreadable output → `stopped`; always `round + 1` |
| `route_after_rewrite` | router | `stopped` → `compose`, else `check` |
| `check` | node (async) | `check_draft` rules; only if clean, the judge (`FactCheck`) on each item with its cited sources; a missing verdict fails the item; budget / unreadable verdict → every item `unchecked`; appends a `checks` line |
| `route_after_check` | router | stopped or no problems → `compose`; problems and rounds left → `rewrite`; else `compose` |
| `compose` | node (async, no I/O) | no draft → `baseline_final` (status `baseline`); else `repair` → `tailored` or `tailored_with_reverts` |
| `_tailored_doc` | helper | the master Markdown with stack line + summary, rewritten bullets per role, and a Projects section |
| `_changes` | helper | what the approval shows: summary before/after, every bullet with the master lines it came from, dropped bullets |
| `file_stem(first, last, job)` | function | `First_Last_Company` (an all-lowercase board slug is capitalised) |
| `render` | node (async) | rebuilds the masker, unmasks, writes `.md/.html/.diff` (+ `.pdf`) into a content-addressed folder, returns `tailored` |

## How `render` works

1. Re-read the master and rebuild the `Masker` in the same order → same placeholders; if the file's sha changed mid-run, use the current file's baseline instead of a stale draft.
2. Build the tailored Markdown; its sha256 names the folder `state/artifacts/resumes/<job>/<first 10 hex>/`.
3. Write Markdown, HTML and a unified diff against the master; print the PDF with [[tailor-render]] when `tailor.pdf` (a failure is reported as `pdf_error`, not raised).
4. Return `tailored`: status, reason, rounds, checks, file (PDF or Markdown), its **sha256**, pdf flag, pages, coverage before → after, stack line, projects, notes, changes, master sha. `prepare` puts it in the packet, so your approval covers that exact file.

## Design decisions

[[ADR-024-tailor-evaluator-optimizer]] · [[ADR-025-pdf-and-artifacts]] · [[ADR-027-reversible-masking]] · [[ADR-026-subgraph-called-from-node]] · [[ADR-008-llm-budget]]

## Concepts used

[[Evaluator-optimizer]] · [[Citations]] · [[LLM-as-judge]] · [[Structured output]] · [[Fail closed]] · [[Reversible masking]] · [[Content-addressed artifacts]] · [[Model roles]] · [[LLM budget]]

## Libraries

[[lib-langgraph]] · [[lib-langchain]] · [[lib-pydantic]] · [[lib-python-stdlib]]

## Config and data

[[config-settings]] (`[tailor]`) · [[data-resume-source]] · [[data-projects]] · [[data-private-values]] · [[data-facts]] · [[Artifacts folder]]

## Tests

[[Test suite#test_tailor_graph.py]] · [[Test suite#test_tailor_rules.py]]

## Gotchas

- `# LEARN:` rules first, judge second: the expensive evaluator only sees drafts that already pass every check code can do.
- `# LEARN:` the loop guard is a counter in state; `max_rounds` is copied at the start so a settings change cannot stretch a run.
- `# LEARN:` content-addressed output: re-running `render` (a retry, a resumed crash) rewrites the same files instead of piling up copies.
- PDFs are not byte-reproducible (Chrome writes a creation date): the folder is named by the Markdown's hash, the packet carries the PDF's own.
- Blocking file I/O in async nodes runs in `asyncio.to_thread` (`langgraph dev` reports blocking calls).

## Related

[[pkg-tailor]] · [[tailor-graph]] · [[tailor-checks]] · [[tailor-prompts]] · [[tailor-resume]] · [[tailor-select]] · [[tailor-render]] · [[Ch11-workflow-patterns]]
