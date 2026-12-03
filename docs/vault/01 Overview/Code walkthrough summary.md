---
type: overview
tags: [jobhunt/overview, jobhunt/walkthrough]
source: docs/walkthrough.md
aliases: [Walkthrough, One job's journey, Code tour]
---

# Code walkthrough summary

> **`docs/walkthrough.md` follows one job posting from a company's board to "qualified", then through its application, naming every function on the way. This note follows it section by section and links each step to its graph and module notes.** Read the original for the function-level detail.

## 1. The 60-second version

Discover fetches ~115 boards in parallel → triage cuts ~19,400 postings to a few dozen (rules, then LLM facts, code verdict, judge) → each application is a checkpointed thread that pauses for you → answers and tailor run inside it → `fill_form` fills the real form and reads it back → `submit` sends at most once → Naukri is scanned and applied to in your Chrome → the tracker reads Gmail → the daily run calls them all; the console answers every pause. **The graphs never call each other; they share the database.** → [[System architecture]], [[Graphs MOC]]

## 2. The layers

Interfaces ([[cli]], Studio) → graphs (`state.py`, `nodes.py`, `graph.py`) → domain code with no LangGraph in it (fetchers, gates, prompts, resolvers) → core services ([[pkg-core]]) → `state/` storage. *Graph files decide the order of things; domain files decide what each thing does.*

## 3. Dependency injection

A node asks the run's context: `get_services(runtime)`, `get_http(runtime)`. `AppContext(mode, services, http)` is every graph's `context_schema` ([[core-context]]); `build_services()` opens `.env`, settings, databases, models, budget ([[core-services]]). Tests pass fakes the same way; Studio passes none. → [[Dependency injection]], [[Runtime context]]

## 4. Discover

`cli.discover()` streams the graph with `max_concurrency=16` → `plan_sources` (`registry.plan()`: sync `data/boards.json`, add discovered boards and 3 feeds, interleave by ATS) → `dispatch` returns one `Send("fetch_source", FetchTask)` per source → `fetch_source` calls `BOARD_FETCHERS[...]` → `HttpClient.get()` (cache, politeness gap, 429/5xx → `TransientHTTPError`) → `JobsRepo.upsert_postings()` (idempotent) → returns one small record. 404 → `not_found` record; transient → `RetryPolicy`; anything else → `fetch_failed` error handler with `goto="collect"`. The `results` reducer concatenates; `collect` writes health and finds candidate boards (round 1); `finish` writes the summary.
→ [[Discover (graph)]], [[discover-nodes]], [[discover-registry]], [[discover-sources-boards]], [[core-http]], [[core-jobs]], [[Errors as data]]

## 5. Triage

`cli.triage()` compiles with `SqliteCache`. `select_jobs` (gate config, masked profile, verdict stamp = settings + `PROMPT_VERSION` + profile hash, title gate) → `route_jd`/`fetch_jd` for list-only boards → `apply_rules` (evidence + gates in a worker thread; passing jobs become `FitTask`s, saved as `pending/awaiting_llm`) → `assess_fit` (pure, cached, `fast` with `FitAssessment`; `BudgetExceeded` raised so never cached) → `review` (code: `fit_score`, `llm_outcome`) → `judge` (borderline only, cached) → `finish`. `jobhunt show <id>` explains a verdict.
→ [[Triage (graph)]], [[triage-nodes]], [[triage-rules]], [[triage-verdict]], [[triage-prompts]], [[core-triage-store]], [[Rules-first funnel]]

## 6. Application (M3)

`cli.apply` → `driver.start()` inside `open_graph()` (checkpointer + Store) → row created (`job:<id>:<n>`), lease taken, `ainvoke(..., durability="sync")`, the thread's position mirrored into the row. Graph: `load_job` → (qualified) `tailor` ∥ `read_form` → `answers` → join → `fill_form` → `prepare` (packet + hash) → `approve` pauses with `interrupt(..., response_schema=Decision)`. `jobhunt approve` resumes with `Command(resume=...)` in another process. `continue` re-runs from the last checkpoint; `history` is read-only time travel.
→ [[Application (graph)]], [[apply-driver]], [[apply-nodes]], [[core-applications]], [[Interrupts]], [[Command resume]]

## 7. Answers (M4)

A subgraph added as a node; reads `job_id, job, channel, reading`, writes back only `answers`. `collect_questions` → `Send` per question → `resolve` (facts rules → bank lookup → `fast` proposal + `judge` check → fit to options) → `ask_you` (one interrupt for everything left) → `save` (your answers into the bank). The resume goes to the parent thread.
→ [[Answers (subgraph)]], [[answers-nodes]], [[answers-resolvers]], [[answers-bank]], [[answers-questions]], [[Batched interrupt]]

## 8. Tailor (M5)

A subgraph *called* from the `tailor` node with explicit state mapping. `load_master` (masked view, keywords, projects, stack line) → `rewrite` (`smart`, `Draft` with citations) → `check` (code rules, then `judge`'s `FactCheck`) → loop ≤ `max_rounds` → `compose` (repair: failing items back to your bullets) → `render` (unmask, Markdown/HTML/diff, PDF in headless Chrome, content-addressed folder). `jobhunt tailor <id>` runs it alone.
→ [[Tailor (subgraph)]], [[tailor-nodes]], [[tailor-checks]], [[tailor-resume]], [[tailor-render]], [[Evaluator-optimizer]]

## 9. Fill form (M6a)

After the join, before `prepare`. Skips are data (`skipped`, `handoff`, `blocked`…). `form_plan()` turns approved answers into `FieldPlan`s; `services.browser.page()` takes the lock and launches or attaches; `greenhouse.fill_form()` fills each kind, waits, reads every field back, lists required fields outside the plan, screenshots. Never clicks submit.
→ [[apply-form]], [[core-browser]], [[apply-channels-greenhouse]], [[Read-back]], [[Launch vs attach]]

## 10. Submit (M6b)

`apply --live` sets `mode=live`; `approve --submit` sets `allow_submit` for that run. First lines read the last attempt; gates; `claim` (partial unique index); `_fill_and_click`: refill + `compare_readback` → `mark_clicked` → click → confirmation / emailed code / thank-you mail → `finish`. `check_sent` pauses for an unconfirmed click.
→ [[apply-submit]], [[core-attempts]], [[core-gmail]], [[At most once]], [[Runbook - live submit]]

## 11. Other ATS forms, the form agent, hand-off (M6c)

`load_job` sets `channel`; `read_form` reads Lever/Ashby/Workable/SmartRecruiters/Recruitee/Breezy forms from the page (allowed hosts, one deterministic reveal, bot-check and password detection, `ENUMERATE_JS`); only an `incomplete` reading calls the [[Form agent]], whose claims `check_reading()` verifies. `handoff` pauses while you apply by hand; `jobhunt done` records it.
→ [[apply-channels-portal]], [[apply-form-agent]], [[Hand-off]], [[Field key]], [[Accessible name]]

## 12. Naukri (M7)

Discover: `site:naukri` goes to `scan_site` in your automation Chrome — search pages, fresh cards, new postings opened for their description; heartbeats per page, progress on the custom stream. Application: `read_form` reads the job page (Apply / company site / applied / closed); approval before the Apply click; `run_drawer` answers each question only from approved answers → rules → bank; an unknown question closes the drawer before its Save → `answers_again` → approve again.
→ [[discover-sources-naukri]], [[apply-channels-naukri]], [[Idle timeout and heartbeat]], [[Custom stream]]

## 13. Tracker (M8)

`fetch_mail` (from the last cursor, metadata only) → `screen` (rules) → `Send` per batch → `classify` (bodies, masked excerpts, one structured call per batch, every answer checked, failures re-asked alone) → `match` (code ties mail to an application; stage moves forward only) → `finish`.
→ [[Tracker (graph)]], [[tracker-nodes]], [[tracker-rules]], [[tracker-prompts]], [[core-mail-store]]

## 14. The daily run and the web console (M9)

`run_daily()` takes `state/runner.lock`, runs each step under its own time limit (discover, triage, continue, apply within caps, requests, track), writes `run_status.json`, sends a toast. The console (`create_app()`, uvicorn on 127.0.0.1) reads rows and pending interrupts, and resumes threads in background tasks; a busy thread's decision is queued — except a live approval.
→ [[Daily run]], [[Web console]], [[runner]], [[web-app]]

## 15. Evaluations (M10)

`jobhunt eval` → `run_suite()`: load fictional cases, build a target over production code (`assess_case`, `propose_and_check`, `sort_texts`), `aevaluate` locally (upload off) or as a LangSmith experiment, summary metrics, compare with the last saved run.
→ [[evals-harness]], [[evals-suites]], [[Runbook - evaluations]], [[LangSmith evaluations]]

## 16. Cross-cutting pieces

Settings ([[core-settings]]), own environment ([[core-env]]), model roles ([[core-models]]), budget ([[core-budget]]), privacy in git / traces / prompts ([[Pre-commit and PII guard]], [[core-tracing]], [[core-pii]]), schema migrations ([[core-db]]), live submits ([[core-attempts]]), Gmail ([[core-gmail]]), the form agent, the browser ([[core-browser]]).

## 17. How it is tested

No network, no cost: `httpx.MockTransport` routes and fake models routed by job title; graph tests run compiled graphs end to end (a new checkpointer per step, like a new process); browser tests run real headless Chrome against local copies of forms via `page.route`; fake agent and mailbox models; offline bag-of-words embeddings; spikes; `pytest -m live`.
→ [[Test suite]], [[Test fakes and fixtures]], [[Live tests]], [[Spikes]]

## 18. Where to change things

The walkthrough's "you want to… / change / and then" table → [[Where to change things]].

## 19. Suggested reading order

1. `playground/jd_summary.py` ([[playground-jd-summary]]) — the whole Graph API in 150 lines
2. discover graph → nodes ([[discover-graph]], [[discover-nodes]])
3. triage graph → nodes → prompts → verdict
4. apply graph → nodes → driver
5. answers graph → nodes → bank → resolvers
6. tailor graph → nodes → checks
7. Greenhouse channel with [[core-browser]] and the fixture
8. [[apply-submit]] with [[core-attempts]]
9. [[apply-channels-portal]], then [[apply-form-agent]] and its tests
10. Naukri source, channel, `_apply_on_naukri`
11. tracker graph → nodes → prompts → rules
12. [[runner]], [[web-app]], [[web-templates]]
13. [[evals-suites]], [[evals-harness]]
14. [[core-context]], [[core-services]]
15. any test file next to what you just read

## Related

- [[Graphs MOC]]
- [[Code MOC]]
- [[System architecture]]
- [[Where to change things]]
- [[Learn MOC]]
- [[Test suite]]
