---
type: module
tags: [jobhunt/module, jobhunt/tracker]
source: src/jobhunt/tracker/nodes.py
milestone: M8
aliases: [tracker/nodes.py, jobhunt.tracker.nodes, fetch_mail, classify, sort_texts, classify_failed]
---
# tracker-nodes

> Nodes of the tracker graph: new mail since the last run, rules screen, one checked LLM call per batch, code match to your applications, summary and cursor.

## Purpose
Implements [[Tracker (graph)]]. Mail bodies are read by the `classify` task itself, masked, and never
enter state or traces ([[ADR-038-mail-privacy]]). Every Gmail call is synchronous (Google's client)
and runs in a worker thread.

## Where it sits
- Wired by [[tracker-graph]]; state in [[tracker-state]].
- Calls [[tracker-rules]] (`screen`, `match`, `STAGE`), [[tracker-prompts]] (`excerpt`, `messages`, `check`, `MailBatch`).
- Services: `gmail` ([[core-gmail]]), `mail` ([[core-mail-store]]), `budget` ([[core-budget]]), `models` ([[core-models]]); masking from [[core-pii]].
- `sort_texts` is the target of the `mail` suite in [[evals-suites]].

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `DAY`, `OVERLAP_S` (60), `GMAIL_PARALLEL` (4) | consts | re-read the last minute (Gmail's `after:` has 1 s steps); Gmail reads at once |
| `new_run_id()` | function | `m<timestamp>-xxxxxx` |
| `_need(services)` | helper | raises `GmailUnavailable` without a token, `RuntimeError` without a mail store |
| `_gather_threads(fn, items)` | helper | `fn` in worker threads, 4 at a time, results in order |
| `fetch_mail` | node | since = `days` input, else cursor − 60 s, else `lookback_days`; list ids (oldest first), skip known, cap `limit`/`max_messages`, read metadata, `store.add` (status `new`); custom stream "fetched" |
| `screen` | node | `rules.screen` per new mail → `pending` / `ignored`; all pending mail (incl. earlier runs) cut into `batch_size` chunks if the LLM is on |
| `route_classify` | router | one `Send("classify", ClassifyTask)` per chunk, else `"match"` |
| `_patterns`, `masker_for(settings)` | helpers | `Masker` over `data/private_values.txt` (cached by mtime) |
| `classify` | node | bodies → short ids `e1..` → `excerpt` → `sort_texts` → `store.classified` (unmasked facts, quote ≤ 300) / `unclassified` / stays `pending` (budget) |
| `sort_texts(services, role, texts)` | async function | one `MailBatch` call, `check`, failed answers asked again **alone** once; `BudgetExceeded` → keep what is checked, flag budget |
| `classify_failed` | error handler | batch mail stays `pending` with the error, `goto="match"` |
| `match` | node | `rules.match` for each sorted mail × candidates; `store.matched` + `store.advance(stage)` or `store.unmatched(why)` |
| `finish` | node | summary + `store.finish_run(run_id, until_epoch)` (where the next run starts) |

## How it works
Summary keys: `fetched`, `ignored`, `sorted` (count per category), `unclassified`, `still_pending`, `llm`, `matched`, `unmatched` (ids), `moved` (job id + stage).

## Design decisions
[[ADR-037-tracker-rules-batched-llm-code-match]] · [[ADR-038-mail-privacy]] · [[ADR-012-fan-out-failures]] · [[ADR-008-llm-budget]]

## Concepts used
[[Batched classification]] · [[Send fan-out]] · [[Reversible masking]] · [[Citations]] · [[Prompt injection defence]] · [[Job progress stages]] · [[Custom stream]] · [[LLM budget]] · [[Model roles]] · [[Errors as data]]

## Libraries
[[lib-langgraph]] · [[lib-langchain]] · [[lib-google-api-python-client]]

## Config and data
`[tracker]` (`lookback_days`, `max_messages`, `llm`, `role`, `batch_size`, `excerpt_chars`, `ats_domains`, `ignore_subjects`) in [[config-settings]]; [[data-private-values]]; tables [[table-mail]], [[table-mail_runs]], [[table-job_progress]].

## Tests
[[Test suite#test_tracker.py]] · [[Test suite#test_evals.py]]

## Gotchas
- `# LEARN:` the fan-out is over **batches**, not mails: one call per `batch_size` mails, several batches in parallel.
- `# LEARN:` a batch answer that fails its check is asked again alone, once; still wrong → not used.
- Gmail lists newest first; reading the oldest first means a capped run is continued by the next one.
- Google's API client is not thread-safe: one client per worker thread ([[core-gmail]]).
- Budget mid-batch: checked answers are kept, unsorted mail stays `pending` rather than `unclassified`.

## Related
[[tracker-graph]] · [[tracker-rules]] · [[tracker-prompts]] · [[core-mail-store]] · [[core-gmail]] · [[Ch15-classification-streaming]] · [[Tracker (graph)]]
