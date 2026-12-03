---
type: storage
tags: [jobhunt/storage, jobhunt/apply]
source: src/jobhunt/tailor/nodes.py, src/jobhunt/apply/nodes.py, src/jobhunt/apply/submit.py, src/jobhunt/core/browser.py
milestone: M5
aliases: [state/artifacts, artifacts/]
---

# Artifacts folder

> **`state/artifacts/` — the files jobhunt generates: tailored résumés, filled-form screenshots, submit evidence and failure snapshots.**

Path: `Paths.artifacts` → `state/artifacts` ([[core-settings]]). Gitignored: résumés carry your real name and contacts.

## Layout

| Sub-folder | Written by | Contents |
|---|---|---|
| `resumes/<job>/<md sha[:10]>/` | `render` node in [[tailor-nodes]] | `<stem>.md`, `.html`, `.diff` (vs `resume_source.md`), `.pdf` when `[tailor] pdf = true` |
| `forms/<job>/<stamp>/` | fill/read nodes in [[apply-nodes]] | `form.png` of the filled form and `job.png` of the posting, for your review |
| `submits/<job>/<stamp>/` | [[apply-submit]] | evidence of a live submit: `before_click.png` and `after_click.png` |
| `snapshots/<YYYY-MM-DD>/` | `snapshot()` in [[core-browser]] | `<job>_<tag>_<HHMMSS>.png` + `.html` (with URL, job, tag and note in a header comment) when something goes wrong |

`<job>` is the job id passed through `safe_name` / `_slug`; `<stem>` is built from your name in [[data-facts]] and the job.

## Design points

- **Content-addressed résumés.** The folder is named by the résumé's own sha256, so a retried or resumed `render` rewrites the same files instead of piling up copies ([[Content-addressed artifacts]], [[ADR-025-pdf-and-artifacts]]).
- The PDF's sha256 is stored in the thread state; [[apply-submit]] re-hashes the file before a live submit and refuses if it changed ([[Approval packet hash]]).
- **Failure snapshots** never raise: screenshot first (it has a timeout), HTML only if the renderer responded. Dated folders older than `[browser] snapshot_keep_days` (14) are pruned on every snapshot ([[Failure snapshot]]).
- Paths stored in state and shown in the console are relative to the project root; the console serves them read-only ([[web-app]]).

## Related

- [[Content-addressed artifacts]]
- [[Failure snapshot]]
- [[tailor-render]]
- [[tailor-nodes]]
- [[apply-nodes]]
- [[core-browser]]
- [[ADR-025-pdf-and-artifacts]]
- [[Storage MOC]]
