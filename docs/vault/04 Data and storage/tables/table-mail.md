---
type: table
tags: [jobhunt/table, jobhunt/tracker]
source: src/jobhunt/core/db.py
milestone: M8
aliases: [mail table]
---

# table-mail

> **One row per Gmail message the tracker has seen. Bodies are never stored: only sender, subject, Gmail's snippet and a short quote.**

Added by migration **6** (M8) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `id` | TEXT PK | Gmail's message id |
| `thread_id` | TEXT | Gmail thread id |
| `received_at` | TEXT NOT NULL | ISO UTC |
| `sender` | TEXT default `''` | `Name <address>` |
| `subject`, `snippet` | TEXT default `''` | header + Gmail's snippet |
| `status` | TEXT, CHECK `new` / `ignored` / `pending` / `classified` / `unclassified` | pipeline position |
| `reason` | TEXT | why ignored / unclassified / unmatched |
| `category` | TEXT, CHECK `confirmation` / `rejection` / `interview` / `assessment` / `offer` / `recruiter` / `other` | the LLM's label |
| `company`, `role` | TEXT | as the mail names them |
| `evidence` | TEXT | a short quote from the mail (checked to occur in it) |
| `job_id` | TEXT, FK → jobs | matched job (by code, or by you) |
| `application_id` | INTEGER, FK → applications | matched attempt |
| `matched_by` | TEXT | `company`, `company+title`, `you` |
| `run_id` | TEXT NOT NULL | tracker run ([[table-mail_runs]]) |
| `classified_at` | TEXT | when sorted |

## Indexes

- `mail_status` on `(status)` — the next batch to sort / match.
- `mail_job` on `(job_id)`.

## Who reads / writes

- **Writes:** [[core-mail-store]] — `add` (new metadata), `set_status`, `classified`, `matched`, `unmatched`; called from [[tracker-nodes]]; `matched` also from [[cli]] (`jobhunt mail link`) and [[web-app]] (link by hand).
- **Reads:** `known` (skip seen ids), `with_status`, `to_match`, `listing`, `counts` ([[cli]] `mail list`, console).

## Privacy

Rules decide from sender / subject / snippet whether a mail is about an application; only those bodies are
read, trimmed to `[tracker] excerpt_chars`, masked, and sorted by the LLM — then discarded ([[ADR-038-mail-privacy]]).

## Related

- [[Tracker (graph)]]
- [[core-mail-store]]
- [[tracker-nodes]]
- [[table-job_progress]]
- [[ADR-037-tracker-rules-batched-llm-code-match]]
- [[Batched classification]]
- [[Test suite#test_tracker.py]]
