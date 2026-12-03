---
type: testing
tags: [jobhunt/testing]
source: tests/
aliases: [tests, pytest suite, test files]
---

# Test suite

> **35 `tests/test_*.py` files, about 325 test functions (more once `parametrize` expands), all offline by default: fake models, a fake network, local HTML pages in real headless Chrome, and a throwaway project home per test.**

## How to run

| Command | What runs |
|---|---|
| `uv run pytest` | every offline test (the `live` ones are deselected) |
| `uv run pytest tests/test_submit_flow.py -k recorded` | one file / one test by name |
| `uv run pytest -m live` | only the [[Live tests]] (real model calls, real `.env`) |
| `uv run ruff check` / `uv run ruff format` | lint + format (also run by [[Pre-commit and PII guard]]) |

Settings from `[tool.pytest.ini_options]` in `pyproject.toml` (see [[config-pyproject]]):

- `testpaths = ["tests"]`
- `asyncio_mode = "auto"`: every `async def test_...` runs on an event loop with no decorator ([[lib-pytest-asyncio]]); `asyncio_default_fixture_loop_scope = "function"`.
- `markers`: `live` ("calls a real model provider (needs API keys)").
- `addopts = "-m 'not live'"`: live tests are skipped unless you pass your own `-m live` (the command-line `-m` wins over the one in `addopts`).

## Shared ideas (read once, they apply everywhere)

- **A fake project home.** The `home` fixture copies `config/` and `samples/` into `tmp_path`, makes an empty `data/` and sets `JOBHUNT_HOME`, so no test reads your [[data-folder]] or writes `state/`. Details in [[Test fakes and fixtures]] and [[Env isolation]].
- **Services injected, not patched.** `make_services(fast=..., judge=..., embeddings=...)` builds the same `Services` object the CLI uses, with fake models in the registry ([[Dependency injection]], [[core-services]]).
- **"A new process" per step.** Application tests open a NEW checkpointer connection and compile a NEW graph for every step (`async with driver.open_graph(...)`), so nothing passes between steps except the checkpoints and the [[Domain database]], exactly like separate CLI runs ([[Checkpointer]], [[Threads]]).
- **Real browser, fake web.** `FixtureBrowser` runs real headless Chrome and answers every request from a local HTML page via `page.route` ([[Route interception]]); tests that need it skip on a machine without Chrome (`need_chrome`).
- **Fakes as oracles.** `routed_model` answers by content (parallel `Send` tasks call models in no fixed order); `FormReaderModel` and `MailReaderModel` decide from what they are shown and can be told to misbehave.
- **Monkeypatched seams.** Most graph tests replace `apply.graph.tailor` with a cheap fake (or a counting one, to prove it is not re-run) and set settle delays such as `UPLOAD_SETTLE_MS` to 0.

## test_answers_bank.py

- **Covers:** the [[Answer bank]] on the LangGraph [[Store]]: exact and semantic lookup of a saved answer for a differently worded question; `compatible()` refuses reuse across a different country, number of years or a negation ("require" vs "not require" sponsorship); saving twice overwrites; namespace labels never contain dots; only the question is embedded, not the whole value.
- **Techniques:** a real `AsyncSqliteStore` on `tmp_path` with `BagOfWordsEmbeddings` (offline vectors); `parametrize` for the compatibility table.
- **Modules:** [[answers-bank]] · [[Store database]] · [[Embedding index]] · [[lib-langgraph-checkpoint-sqlite]]

## test_answers_dates.py

- **Covers:** `to_date` for absolute dates ("24 Dec 2026", ISO, d/m/y and m/d/y) and relative ones ("tomorrow", "in 7 days", "within 15 days", "in 1 month") counted from the day the form is filled; an ambiguous `08/12/2026` or an impossible date gives `None`, never a guess.
- `add_months` keeps the day or ends the month; `format_date` follows the field's placeholder (`MM/DD/YYYY`, `DD.MM.YY` ...).
- The availability rule: an availability date comes from the notice period, "available in N days" never answers a start date; a date question takes only a date; "in N days, a weekday" that lands on a weekend moves back to Friday (`last_weekday`); a last-working-day text field gets a date computed today from the last-working-days fact.
- **Techniques:** a fixed Monday as "today"; `parametrize`; calls the answers node's private `_validate`/`_finalize` helpers directly.
- **Modules:** [[answers-dates]] · [[answers-resolvers]] · [[answers-nodes]] · [[answers-facts]]

## test_answers_flow.py

- **Covers:** the [[Answers (subgraph)]] inside a real application thread: rules answer from facts, legal and salary questions never reach the LLM; the LLM answers only what the judge confirms; everything left is asked in ONE pause ([[Batched interrupt]]).
- The pause inside the subgraph pauses the parent thread; resuming the parent resumes it; the parallel `tailor` branch is not run again.
- Your answers are saved in the Store and answer the next application; an invalid answer is asked again; rejecting at the questions ends the application.
- **Techniques:** `routed_model` + `structured(Proposal/AnswerCheck)`; `BagOfWordsEmbeddings`; `fake_http`; a counting fake `tailor` via `monkeypatch`; every step a new `open_graph`.
- **Modules:** [[answers-graph]] · [[answers-nodes]] · [[answers-bank]] · [[apply-driver]] · [[apply-graph]] · [[Subgraphs]] · [[Command resume]]

## test_answers_resolvers.py

- **Covers:** the rule resolvers over confirmed facts: plain questions (name, email, location, notice period, "can you join within N days"); legal questions are jurisdiction-aware; a salary question reads exactly one fact; legal-name variants; first and last name stay separate.
- "Other" is chosen only for a value no option names, and never for salary or a model answer; years-of-experience and skill questions; questions seen on Naukri; typos read narrowly; EEO/consent questions; no rule gives `None` and a missing fact gives `Ask`.
- `match_option`, the strict option matcher: year ranges ("4-6 Years", "5+"), notice-period bands, LPA salary bands, country names with calling codes, decline/consent options, and `None` when two ranges overlap or units do not match.
- **Techniques:** a large `parametrize` table on fictional facts; the triage `GateConfig` for home-country rules.
- **Modules:** [[answers-resolvers]] · [[answers-facts]] · [[Facts file]] · [[Home-country gates]] · [[triage-rules]]

## test_application.py

- **Covers:** the [[Application (graph)]] and its driver: a qualified job pauses for approval then finishes; reject at approval; a `needs_me` job pauses for review first; an invalid answer at a pause changes nothing; an approval for another packet asks again ([[Approval packet hash]]).
- Crash then continue from the last checkpoint; the lease blocks a second runner ([[Leases]]); one open attempt per job and a new thread per attempt.
- History and a fork: re-running from an old checkpoint and forking with `aupdate_state` + `Command(resume=...)` ([[Time travel]]); `prune` deletes checkpoints but keeps the record; submit is live only if both the thread and the run say so ([[Dry run vs live]]); the Studio graph compiles with the expected nodes.
- **Techniques:** each `open_graph` is a separate "process"; `monkeypatch` swaps `prepare` for a crashing version, then restores it ("fixed and restarted"); `pytest.raises(AlreadyOpen / Busy)`.
- **Modules:** [[apply-graph]] · [[apply-driver]] · [[apply-submit]] · [[core-applications]] · [[table-applications]] · [[Checkpointer]] · [[Interrupts]]

## test_application_form.py

- **Covers:** `fill_form` inside an application thread: questions, your answers, then the real browser code fills the local Greenhouse form, and the approval packet shows exactly what the form holds.
- With no PDF résumé, no browser is opened at all.
- **Techniques:** `FixtureBrowser` + `form_html()`; `need_chrome`; `fake_http`; fake `tailor` and `UPLOAD_SETTLE_MS = 0` via `monkeypatch`. Its `API`, `FACTS`, `FORM` and `JOB` constants are reused by `test_submit_flow.py`.
- **Modules:** [[apply-nodes]] · [[apply-form]] · [[apply-channels-greenhouse]] · [[apply-driver]] · [[Read-back]]

## test_attempts.py

- **Covers:** the fail-closed submit protocol without a browser ([[ADR-030-live-submit-protocol]]): one blocking attempt per job; a clicked attempt can never be marked "not sent" by code; a Naukri drawer closed before its Save is withdrawn with evidence; a confirmed attempt blocks forever; stale `started` attempts expire.
- The uniqueness is SQLite's, not Python's: even a raw `INSERT` of a second open attempt raises `sqlite3.IntegrityError` ([[Partial unique index]]).
- Gmail side: used codes are remembered; codes are anchored and company-checked; the company may be named in the subject only; the reader finds the company's thank-you mail and a Greenhouse code named in the subject; mail text prefers the plain part and drops styles.
- `compare_readback`: the refill must match what you approved.
- **Techniques:** `open_domain_db` on `tmp_path`; back-dating `started_at` with raw SQL to test expiry; hand-built Gmail message dicts.
- **Modules:** [[core-attempts]] · [[core-gmail]] · [[apply-submit]] · [[table-attempts]] · [[table-otp_codes]] · [[Attempt lifecycle]] · [[Security codes]] · [[At most once]]

## test_console.py

- **Covers:** the [[Web console]] through FastAPI's test client: pages list what waits and escape text that came from the web (a `<script>` in a job title); foreign forms and hosts are refused (CSRF token, `Origin`, `Host`).
- An approval resumes the thread; a live approval needs the checkbox AND the typed company name; a busy thread queues a decision but never a live approval; questions are answered in the page; a saved page says "working" from the click until the next pause.
- Closing the store stops its batch task; files are served from `state/artifacts` only; the tracker streams its progress over SSE (a wrong token gets 403).
- **Techniques:** `fastapi.testclient.TestClient`; real threads (checkpointer + store on the test home); jobs on Lever (no browser, form "unavailable") and Workday (a hand-off); fake `tailor` and a watched `driver.apply_request` via `monkeypatch`. Its `setup`, `start` and `packet_hash` helpers are imported by `test_console_view.py`.
- **Modules:** [[web-app]] · [[web-templates]] · [[apply-driver]] · [[Runbook - console]] · [[ADR-040-web-console]]

## test_console_view.py

- **Covers:** the dashboard of [[ADR-044-console-redesign]]: every (stage, outcome) lands in exactly one bucket (waiting, running, sent, dry run, declined, other); the ring adds up and starts at twelve o'clock; bars are log-scaled so small numbers stay visible; the stepper follows the pause; times read short.
- The store's overview counts applied and not applied, and lists jobs kept by triage but never applied to.
- Pages: the dashboard shows both; "apply" starts a live application that stops for you; a browser form post with its own `Origin` works while `Origin: null` is refused; an ended attempt offers Apply again but a sent job never does; pages allow only their own script and style ([[Content Security Policy]]).
- **Techniques:** the view model tested on plain dicts (no app); page tests reuse `test_console`'s fixture.
- **Modules:** [[web-view]] · [[web-app]] · [[web-static]] · [[core-applications]] · [[Application stages]]

## test_core.py

- **Covers:** environment isolation: values from the project `.env` win, inherited provider variables (and `LANGSMITH_TRACING`) are removed, unrelated ones untouched ([[Env isolation]]).
- Layered settings: `deep_merge` merges tables and replaces values; `data/preferences.toml` and `data/models.toml` override the public defaults key by key.
- Model roles: the public `config/models.toml` defines every role; the registry returns an injected model and rejects an unknown role; `Price.cost`.
- The DB: migrations are idempotent. The budget: usage is recorded from callbacks, a hard stop at the cap, and the cap is per day.
- **Techniques:** `activate_project_env(..., environ=dict)` on a plain dict; the `home` fixture; `fake_model` messages carrying `usage_metadata`; an injected `today`.
- **Modules:** [[core-env]] · [[core-settings]] · [[core-models]] · [[core-db]] · [[core-budget]] · [[Schema migrations]] · [[table-llm_usage]] · [[LLM budget]]

## test_discover_graph.py

- **Covers:** the [[Discover (graph)]] end to end on a fake network: every source becomes one parallel task and the reducer merges results ([[Send fan-out]]); one failing source never fails the run and never looks like "no jobs".
- Transient failures are retried, bugs are not; a hanging source times out, is retried, then recorded; even if EVERY source fails the run still reaches `collect` and `finish`.
- Round 1 probes boards linked from new job descriptions; a second run is idempotent (same postings, zero new); `--only` and no feeds; no sources goes straight to finish; a bad boards file is reported; `interleave` spreads hosts.
- **Techniques:** `Routes` / `Seq` with `httpx.ConnectError` and status codes per URL; a tiny `node_timeout`; the Studio graph compiles with its error handler and policies.
- **Modules:** [[discover-graph]] · [[discover-nodes]] · [[discover-registry]] · [[core-http]] · [[RetryPolicy]] · [[TimeoutPolicy]] · [[Error handlers]] · [[Errors as data]]

## test_evals.py

- **Covers:** the evaluation harness of [[ADR-041-evaluations]], offline: the fit suite scores every case and saves the run; the answers suite counts false answers apart ([[False-answer rate]]); the mail suite sorts in batches and compares runs; repetitions run each case again; each mail repetition sorts again; the evaluators themselves.
- A local run never reaches the network; LangSmith mode needs `LANGSMITH_API_KEY`; a LangSmith dataset is created once and only new cases are added.
- **Techniques:** LangSmith's `aevaluate` with upload off, over the real case files in `samples/`; fake models with known answers (`routed_model`, `mail_reader`); `requests.Session.request` monkeypatched to fail if anything is sent; a `FakeClient` standing in for the LangSmith client.
- **Modules:** [[evals-harness]] · [[evals-suites]] · [[Evaluation runs folder]] · [[LangSmith evaluations]] · [[Runbook - evaluations]]

## test_form_agent.py

- **Covers:** the [[Form agent]] (a `create_agent` with read-only tools) on a posting whose form hides behind an "I'm interested" button, with questions in plain `<div>`s and a hint that tries to instruct the agent.
- Must hold whatever the model does: nothing is ever typed; a label is only text a tool showed for THAT field; the page never leaves the posting's site; a model that wanders is stopped and the form goes to you.
- Also: with two Apply buttons the agent chooses; a tool that does not exist cannot be called; no form and no button means you apply; a form that wants a password is handed to you without any model; `check_reading` accepts only snippets shown for that field.
- **Techniques:** `FormReaderModel` with `behaviour` = `obey`, `foreign`, `invent`, `tool`, `loop`, `first_button`; `portal_hidden.html` in `FixtureBrowser`; `need_chrome`.
- **Modules:** [[apply-form-agent]] · [[apply-channels-portal]] · [[create_agent]] · [[Prompt injection defence]] · [[Hand-off]] · [[ADR-033-form-agent-constrained-reader]]

## test_form_rules.py

- **Covers:** the browser-free parts of M6a: the fill plan from answers; the résumé goes to the real résumé field, not an autofill box; the calling code from facts; text/value/phone matching rules; `place_score` picks the city, not a lookalike; Greenhouse URL helpers; `packet_form` keeps what you approve; `parse_greenhouse` reads location and compliance questions.
- The browser layer: `FileLock` is exclusive; a busy browser waits, then gives up with `BrowserBusy`; old failure snapshots are pruned; in attach mode, `ensure_chrome` starts your Chrome when its debugging port is closed.
- **Techniques:** `tmp_path` lock files and snapshot folders; a stand-in "Chrome" that is a Python one-liner listening on a free port.
- **Modules:** [[apply-form]] · [[apply-channels-greenhouse]] · [[answers-questions]] · [[core-browser]] · [[Launch vs attach]] · [[Failure snapshot]]

## test_gmail_login.py

- **Covers:** `jobhunt gmail-login`: the login asks for `gmail.readonly` only and saves a refreshable token; a missing client file and a "web" client are refused; nothing is saved when read access was not granted; a relative token path is read from the project root.
- The command saves the token and sets `token_path` in `data/preferences.toml` once, leaves your own `[gmail]` section alone, fails clearly without a client file; an expired token says how to fix it.
- **Techniques:** Google's `InstalledAppFlow.from_client_secrets_file` monkeypatched with fake credentials (no browser, no network); Typer's `CliRunner`; `GmailReader.health` patched.
- **Modules:** [[core-gmail]] · [[core-services]] · [[cli]] · [[data-gmail-credentials]] · [[data-preferences]] · [[CLI reference#jobhunt gmail-login]] · [[ADR-042-gmail-login]]

## test_greenhouse_form.py

- **Covers:** the Greenhouse filler against a local copy of the form's DOM: every kind of field is filled AND read back (text, textarea, react-select, the phone's country picker, late-loading city suggestions, checkboxes, the file).
- A value the page drops after filling is caught by the read-back; dropdowns that start working late get a second try; a required field the plan does not cover is reported, never guessed; an option that does not exist commits nothing.
- Voluntary self-identification failures are warnings; the phone country needs a fact; a race question's gate is answered (or declined) first; a redirect off greenhouse.io is refused; a page without a form is reported; Submit is never pressed.
- **Techniques:** `FixtureBrowser` + `form_html(extra, submit_mode)`; page hooks such as `window.MENUS_LATE_MS` and `window.buildSelect`; `UPLOAD_SETTLE_MS = 0`.
- **Modules:** [[apply-channels-greenhouse]] · [[Read-back]] · [[Route interception]] · [[ADR-029-greenhouse-dry-run-fill]]

## test_http.py

- **Covers:** the shared HTTP client: the cache serves repeat requests without the network; `fresh` ignores the cache but refreshes it; a 404 is data (and cached) while 429 and 5xx are `TransientHTTPError`; connection errors and timeouts are transient; the per-host politeness gap spaces requests per host only.
- **Techniques:** `Routes` counting calls per URL; the `Seq` helper (one answer per call); an `HttpCache` file on `tmp_path`.
- **Modules:** [[core-http]] · [[HTTP cache database]] · [[table-http_cache]] · [[lib-httpx]]

## test_jd_summary.py

- **Covers:** the M0 learning graph, and the patterns every later graph test reuses: test one node alone (`graph.nodes["clean"].invoke(state)`); the happy path where the judge accepts the first summary; a judge rejection loops back once; the loop stops after max attempts; an exhausted budget becomes state, not an exception; the graph's shape.
- **Techniques:** `fake_model` queues the exact replies each role gives; `structured(...)` builds tool-call messages for structured output; `astream(stream_mode="updates")`.
- **Modules:** [[playground-jd-summary]] · [[JD summary (graph)]] · [[Runtime context]] · [[LLM-as-judge]] · [[Errors as data]]

## test_jobs_repo.py

- **Covers:** idempotent job upserts: a new posting is counted once and a stored JD is never shortened; an unchanged posting is touched at most once a day.
- The board registry: curated boards are added and removed by sync; discovered candidates are verified or rejected; a fail streak retires discovered boards after `RETIRE_AFTER_NOT_FOUND`.
- **Techniques:** the `jobs_repo` fixture (a fresh SQLite file in `tmp_path`).
- **Modules:** [[core-jobs]] · [[table-jobs]] · [[table-job_texts]] · [[table-boards]] · [[Board registry]]

## test_live_models.py

- **Covers:** one real call per chat role (`fast`, `smart`, `judge`) asking for structured output, and one embedding call whose length must equal the configured `dims`. Fails if a provider returns no token usage (the budget could not count it).
- **Techniques:** marked `live` (deselected by default); real `build_services()`.
- **Modules:** [[Live tests]] · [[core-models]] · [[core-services]] · [[Model roles]] · [[lib-openai-models]]

## test_live_triage_eval.py

- **Covers:** the triage LLM stage against the 10 labelled postings in `samples/triage_eval.jsonl` with the sample profile; passes at 75% accuracy or better on labelled cases.
- **Techniques:** marked `live`; prints one line per case with `-s`.
- **Modules:** [[Live tests]] · [[triage-evaluation]] · [[samples-folder]]

## test_naukri_flow.py

- **Covers:** Naukri inside an application thread ([[ADR-036-naukri-apply-after-approval]]): a dry run reads the job page and never clicks Apply; your approval comes BEFORE the Apply click; a one-click job is applied by the click itself, recorded first.
- Drawer questions are answered from rules over your facts and saved answers, and the résumé uploaded; an unknown question closes the drawer before its Save, comes back to you and needs approval again; an optional question nothing answers is skipped; an answer that does not land sends nothing.
- Jobs the Apply button cannot take (company site, already applied) are handed to you; an expired posting ends the thread; a login wall before the click sends nothing; Naukri switched off hands its jobs to you; the page URL carries the job id.
- **Techniques:** `NaukriSite` (a fake naukri.com) in `FixtureBrowser`; `need_chrome`; shortened `SETTLE_MS`; every step a new `open_graph`.
- **Modules:** [[apply-channels-naukri]] · [[discover-sources-naukri]] · [[apply-graph]] · [[Hand-off]] · [[Write-ahead record]]

## test_naukri_source.py

- **Covers:** Naukri as a discover source ([[ADR-035-naukri-scan-in-the-browser]]): cards parsed with ids, ages and dates; posting ages ("5 Hours Ago", "3+ weeks ago"); search URLs and daily rotation; login pages and bot checks stop reading; the description carries the experience band triage reads.
- The scan inside the discover graph: fresh postings saved with their full description; a second scan does not open known postings again; a login wall stops the scan and says why; a page that never loads is stopped by the idle timeout; Naukri is not scanned unless enabled; settings reject inverted delays.
- **Techniques:** parsing tests run without Chrome (only the `site` fixture needs it); `site.hang_search` for a page that never answers; `TimeoutPolicy` and `astream(stream_mode=["custom", "updates"])` to watch heartbeats and progress.
- **Modules:** [[discover-sources-naukri]] · [[discover-graph]] · [[triage-rules]] · [[Idle timeout and heartbeat]] · [[Custom stream]]

## test_pii.py

- **Covers:** private-value loading ignores comments and short values; a phone matches with any separators and with or without its country code; every value's pattern matches itself; a salary matches every digit grouping; `mask` replaces values and e-mails; only example.com/.org/.net e-mails are allowed.
- The pre-commit guard blocks a private value without printing it, and blocks personal-data paths (`data/`, `state/`, `.env`); the LangSmith anonymizer masks nested trace payloads.
- **Techniques:** `scripts/pii_guard.py` loaded with `importlib.util.spec_from_file_location`; a fictional values file in `tmp_path`; a temporary staged file written inside `tests/` (the guard resolves paths from the repo root) and deleted in `finally`.
- **Modules:** [[core-pii]] · [[core-tracing]] · [[Pre-commit and PII guard]] · [[data-private-values]] · [[Privacy model]]

## test_portal_flow.py

- **Covers:** other ATS forms inside an application thread (M6c): a Lever form is read from the page, answered and filled; a live portal application is sent once and confirmed; the form agent reads a form the page does not label.
- A Workday job waits for you to apply by hand; skipping a handed-off job records nothing as sent; a form that needs an account is handed to you.
- **Techniques:** `portal_form.html` and `portal_hidden.html` in `FixtureBrowser`; `form_reader()`; `FakeGmail` imported from `test_submit_flow.py`; `NotWaiting` from the driver.
- **Modules:** [[apply-channels-portal]] · [[apply-form-agent]] · [[apply-submit]] · [[Hand-off]] · [[ADR-032-portal-forms-read-from-the-page]]

## test_portal_form.py

- **Covers:** the generic portal filler on a local form with one of every control: the reader finds every control (labels, fieldsets, Yes/No buttons, a shadow root, an iframe) under keys that survive a reload ([[Field key]]); the filler writes ONLY the plan, by key, and reads every field back.
- A combobox value is CHOSEN from its suggestions, never left typed; a date picker and a re-rendered upload on a Workable-like form; required fields outside the plan and vanished fields are problems.
- The form never leaves the posting's site; a bot check instead of a form is handed to you; the submit button and the confirmation are found for the live protocol; Ashby's required-label class and success page; the site's own form error after the click ends the wait.
- **Techniques:** `FixtureBrowser` with `portal_form.html` plus per-test `<!-- EXTRA -->` markup.
- **Modules:** [[apply-channels-portal]] · [[Accessible name]] · [[Read-back]] · [[ADR-032-portal-forms-read-from-the-page]]

## test_runner.py

- **Covers:** the [[Daily run]]: every step in order and what waits; the per-channel daily cap holds across runs; a failing step is recorded and the run goes on; a step that runs too long is stopped; only one run at a time; Naukri waits when the automation Chrome is not running; a stopped application is continued; queued decisions are applied but live approvals never; the toast text.
- **Techniques:** fake HTTP, no boards or feeds, fake models; jobs on a site with no filler so every thread pauses for a hand-off; `runner.notify.toast` monkeypatched to collect toasts; a held `FileLock` simulates a second run.
- **Modules:** [[runner]] · [[core-notify]] · [[core-browser]] · [[Run status files]] · [[script-notify]] · [[ADR-039-daily-runner]]

## test_setup.py

- **Covers:** `jobhunt init` creates the gitignored folders and starter files (data templates from `samples/`, `.env` from `.env.example`, a private-values file with only comments) and never overwrites anything that exists.
- **Techniques:** `fresh_clone` copies `samples/` and `.env.example` into `tmp_path`; the created files are parsed with the real loaders (facts, projects, boards, private values).
- **Modules:** [[core-setup]] · [[data-folder]] · [[samples-folder]] · [[env-file]] · [[CLI reference#jobhunt init]]

## test_sources.py

- **Covers:** each ATS fetcher normalises postings (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Breezy) into ids, locations and JD text; Greenhouse's double-escaped HTML becomes text; the fast unescape matches the stdlib; Lever's JD keeps intro, lists and closing; a large SmartRecruiters board reads one country.
- Errors: 404 is `BoardNotFound`, a bad shape, 403 or non-JSON is `SourceError`; feeds normalise and detect ATS postings; `extract_board_links` and `detect_posting`.
- **Techniques:** synthetic JSON payloads in `Routes`; `parametrize` per ATS.
- **Modules:** [[discover-sources-boards]] · [[discover-sources-feeds]] · [[discover-sources-links]] · [[discover-sources-text]] · [[discover-sources-base]]

## test_spike_agent_in_node.py

- **Covers:** an M0 spike kept as a test: a `create_agent` run inside a node of a checkpointed graph leaves no trace in the parent thread when compiled with `checkpointer=False`; by default (`None`) it inherits the parent's checkpointer and writes under a child namespace.
- **Why:** the form agent reads web pages; inheriting the checkpointer would save every page dump and could resume half-way against a reloaded page.
- **Techniques:** `InMemorySaver`; `fake_model` + `tool_call`.
- **Modules:** [[Spikes]] · [[apply-form-agent]] · [[create_agent]] · [[Subgraphs]] · [[Checkpointer]]

## test_submit_flow.py

- **Covers:** live submit end to end ([[ADR-030-live-submit-protocol]]): a live approval with your submit permission refills, re-verifies, records the click FIRST, clicks once and sees the confirmation.
- Nothing is clicked without your permission, with the master switch off, with unhealthy Gmail, with too many unresolved attempts, or with a changed résumé file ("gates refuse before any click").
- An emailed security code is read from Gmail and entered; no confirmation asks "did it go through?" and records your answer; the company's thank-you mail confirms a silent page; no code entered means no receipt counts; a recorded click is NEVER repeated; a form that changed since approval goes back to you, unclicked.
- **Techniques:** `FakeGmail` (queued codes, receipts, health); the fixture's `window.SUBMIT_MODE` (`record`, `confirm`, `otp`, `silent`); `FixtureBrowser.submits` counts presses per page.
- **Modules:** [[apply-submit]] · [[apply-channels-greenhouse]] · [[core-attempts]] · [[core-gmail]] · [[At most once]] · [[Write-ahead record]] · [[Permission in context]] · [[Security codes]]

## test_tailor_graph.py

- **Covers:** the [[Tailor (subgraph)]] end to end: a faithful draft passes rules then judge in one round; findings go back to the writer and the loop is bounded ([[Evaluator-optimizer]]); whatever still fails after the last round is reverted to your wording; the judge is fail-closed and only runs on drafts that pass the rules.
- No LLM (budget reached, setting off, no JD) uses the deterministic baseline; no master résumé (or one without a work-experience section) gives status `missing` and writes no artifacts; rendering again rewrites the same files; private values never reach a model; inside an application a resume does not re-run tailoring.
- One real PDF render in headless Chrome (skipped when Chrome is missing).
- **Techniques:** `FakeToolChatModel` with recording wrappers; `structured(Draft / FactCheck)`; `hashlib` to check the stored `sha256`.
- **Modules:** [[tailor-graph]] · [[tailor-nodes]] · [[tailor-render]] · [[Fail closed]] · [[Content-addressed artifacts]] · [[ADR-026-subgraph-called-from-node]]

## test_tailor_rules.py

- **Covers:** the deterministic half of tailoring, one test per kind of violation: the master view (ids, masking, no header); the `Masker` is consistent and reversible; Markdown parse/render round trip; whole-word terms and keyword ranking; the stack line uses only listed skills; projects need a specific tag; the baseline puts matching bullets first.
- Checks: invented numbers, invented terms, a private placeholder, excess length; citations must be real bullets of the same role; structure and bullet counts; summary numbers must come from what it cites; `repair` reverts only failing items (or a broken role, then tops up); checks never mutate the draft.
- Rendering: HTML is escaped and links are http(s) only; `page_count` reads PDF page objects; the file stem reads well to a recruiter.
- **Modules:** [[tailor-checks]] · [[tailor-resume]] · [[tailor-select]] · [[tailor-render]] · [[core-pii]] · [[Citations]] · [[Reversible masking]]

## test_tracker.py

- **Covers:** the [[Tracker (graph)]]: mail not about an application is ignored by rules and its body never read; several emails per LLM call; a missing, invented or swapped answer is asked again alone and never used unchecked ([[Batched classification]]).
- What the model sees is masked (private values, every address, phone numbers) and trimmed; code matches mail to applications, ambiguity and unknown companies go to you; a job's stage only moves forward; a rejection ends it; a second run reads only new mail.
- LLM off or budget reached: job mail waits; without Gmail the run says so.
- **Techniques:** `FakeMailbox` (counts body reads); `mail_reader(behaviour)` with `drop`, `invent`, `crosstalk`; `astream(stream_mode=["custom", "updates"])` to see batches run in parallel.
- **Modules:** [[tracker-graph]] · [[tracker-rules]] · [[tracker-prompts]] · [[tracker-nodes]] · [[core-mail-store]] · [[table-mail]] · [[table-job_progress]] · [[Job progress stages]]

## test_triage_graph.py

- **Covers:** the [[Triage (graph)]] with fake models: rules first, only jobs passing every rule reach the LLM ([[Rules-first funnel]]); the verdict comes from code (fit score thresholds), the judge only for borderline.
- A profile change re-triages everything; a cache hit skips the model ([[CachePolicy]]); an exhausted budget leaves jobs pending (not cached) and retried next run; `--no-llm` turns a rule "pass" into "qualified"; a list-only board's description is fetched; a missing profile fails before any work; reasons are JSON lists.
- **Techniques:** `InMemoryCache`; `routed_model` (answers by job, since `Send` tasks run in no fixed order); `structured(FitAssessment / JudgeVerdict)`.
- **Modules:** [[triage-graph]] · [[triage-nodes]] · [[triage-verdict]] · [[core-triage-store]] · [[table-triage]] · [[LLM budget]]

## test_triage_rules.py

- **Covers:** the deterministic gates: work-mode classification (remote / onsite / unknown, including "not a remote role"); required years from JD text; whole-word, clamped stack score; a sponsorship refusal wins; title gates; location and country gates (remote abroad, foreign onsite, sponsorship offered abroad); country gates off without a home country; onsite rules; years, leadership and staffing scoring; a settings change changes the rules version.
- **Techniques:** a `config(**gates)` helper building `GateConfig` from fictional home places; large `parametrize` tables.
- **Modules:** [[triage-rules]] · [[core-settings]] · [[Home-country gates]] · [[Rules-first funnel]]

## test_triage_scoring.py

- **Covers:** the fit score from must/nice requirements; a dealbreaker caps the score and skips; verdict thresholds (70 qualified, 45-69 borderline, below 45 skipped); `skip_below` must not exceed `qualify_at`; `trim_jd` keeps the opening and the requirements; the profile is masked before any LLM.
- **Modules:** [[triage-verdict]] · [[triage-prompts]] · [[triage-profile]] · [[Profile minimisation]]

## Related

- [[Test fakes and fixtures]]
- [[Live tests]]
- [[Pre-commit and PII guard]]
- [[Spikes]]
- [[lib-pytest]]
- [[lib-pytest-asyncio]]
- [[Ch02-tooling]]
- [[Dependency injection]]
- [[Route interception]]
