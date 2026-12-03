---
type: testing
tags: [jobhunt/testing]
source: tests/conftest.py, tests/fakes.py, tests/http_fakes.py, tests/browser_fakes.py, tests/naukri_site.py, tests/fixtures/
aliases: [conftest, fakes.py, FixtureBrowser, fake models, test fixtures]
---

# Test fakes and fixtures

> **The test doubles that let 300+ tests run offline and free: a throwaway project home, fake chat models and embeddings, a fake network, a real headless Chrome answering from local HTML, and a fake naukri.com.**

Why fakes and not mocks: each fake has the SAME interface as the real thing and is injected through `Services` / the graph's context ([[Dependency injection]]), so the code under test runs unchanged. Nothing patches LangGraph itself.

## tests/conftest.py — shared fixtures

| Fixture | Gives | Notes |
|---|---|---|
| `home` | a fake project root in `tmp_path` | copies the real `config/` and `samples/`, makes an empty `data/`, sets `JOBHUNT_HOME` (read by `project_root()` in [[core-settings]]). Tests never read your [[data-folder]] or `.env`, never write `state/` ([[Env isolation]]). |
| `make_services` | `make_services(cap=2.0, today=None, **models)` | real `load_settings` + `parse_models_config`; the budget on an in-memory DB (`open_domain_db(":memory:")`); jobs, triage, applications, attempts and mail stores on `state/jobhunt.db` under the fake home; `ModelRegistry(configs, overrides=models)` so `fast=`, `smart=`, `judge=`, `embeddings=` are fakes. |
| `jobs_repo` | a `JobsRepo` on `tmp_path/jobs.db` | for repo-only tests ([[Test suite#test_jobs_repo.py]]). |
| `need_chrome` | re-exported from `browser_fakes` | skips a test when headless Chrome cannot start. |

Modules: [[core-services]] · [[core-budget]] · [[core-models]] · [[core-db]] · [[core-jobs]] · [[core-applications]] · [[core-attempts]] · [[core-mail-store]] · [[core-triage-store]]

## tests/fakes.py — fake models and embeddings

| Name | What it is | Used by |
|---|---|---|
| `FakeToolChatModel` | LangChain's `GenericFakeChatModel` with a no-op `bind_tools`, so `with_structured_output` and agents work on it | every fake below; [[Test suite#test_tailor_graph.py]] |
| `fake_model(*messages)` | a queue of replies, in order; `disable_streaming=True` (the streaming path would drop tool calls) | [[Test suite#test_jd_summary.py]], [[Test suite#test_core.py]], [[Test suite#test_spike_agent_in_node.py]] |
| `structured(Schema, **fields)` | an `AIMessage` whose tool call parses into `Schema(**fields)`; validates the fields up front | triage, answers, tailor, evals tests |
| `tool_call(name, **args)` / `usage()` | one tool-call message / fake `usage_metadata` (100 in, 20 out) so the budget can count | agents, budget tests |
| `RoutedFakeChatModel` / `routed_model(routes)` | answers by CONTENT: the first route key found in the last message wins | parallel `Send` tasks ([[Test suite#test_triage_graph.py]], [[Test suite#test_answers_flow.py]], [[Test suite#test_evals.py]]) |
| `BagOfWordsEmbeddings` | words hashed into a 1536-dim unit vector: shared words, high score | the [[Store]] / [[Answer bank]] with no network |
| `FormReaderModel` / `form_reader(behaviour)` | a tool-calling model that reads a form the way the form agent's prompt asks, deciding from tool results | [[Test suite#test_form_agent.py]], [[Test suite#test_portal_flow.py]] |
| `MailReaderModel` / `mail_reader(behaviour)` | sorts each `<email>` in a batch by keywords (an oracle), quoting the deciding sentence | [[Test suite#test_tracker.py]], [[Test suite#test_evals.py]], [[Test suite#test_console.py]] |

**Misbehaviour switches** (the point of these fakes: prove the checks hold when the model is wrong):

- `form_reader`: `obey` (follows the injected hint), `foreign` (labels a field with another field's text), `invent` (labels a key not on the page), `tool` (calls a tool that does not exist), `loop` (never answers), `first_button` (reveals with the first Apply button). See [[Prompt injection defence]], [[Form agent]].
- `mail_reader` (batch calls only): `drop` (leaves the last email out), `invent` (quotes text not in the email), `crosstalk` (swaps two answers), `always_invent`. See [[Batched classification]].

LEARN comment in the file: `with_structured_output` is built on `bind_tools` (the schema is offered as a tool), so a fake that accepts `bind_tools` and returns schema-shaped tool calls works for structured output AND for agents ([[Structured output]], [[create_agent]]).

## tests/http_fakes.py — a fake network

- `Routes(table)`: an `httpx.MockTransport` handler. A route value is a JSON-able payload (200), an int status, an exception instance (raised, e.g. `httpx.ConnectError`), or a `Seq([...])` used one per call (the last repeats). Unknown URLs answer 404. `routes.calls` counts requests per URL.
- `fake_http(routes, cache=None, ttl=0)`: a real `HttpClient` from [[core-http]] with throttle 0 and the mock transport, so retries, caching and error classification are the real code.
- Used by discover, triage, application, console, runner and evals tests. Library: [[lib-httpx]].

## tests/browser_fakes.py — real Chrome, fake web

- `FixtureBrowser(routes)`: same interface as `BrowserProvider` in [[core-browser]] (an async `page()` context manager), so it is injected through `Services`. Each `page()` launches headless Chrome (`channel="chrome"`, 1280x900, 8 s default timeout) and intercepts EVERY request with `page.route("**/*")`: a URL containing a route key gets that HTML (or a handler's result: HTML, a dict for `route.fulfill` such as a 302, or `None` to abort); anything else is aborted ([[Route interception]]).
- After each page it records `submitted` (`window.__submitted`) and `submits` (`window.__submits`), which is how tests prove "Submit was pressed exactly once" or "never".
- `form_html(extra, submit_mode)`: the Greenhouse fixture with markup inserted at `<!-- EXTRA -->` and `window.SUBMIT_MODE` set.
- `chrome_available()` checks once per session; `need_chrome` skips when it is false.
- LEARN comment: interception tests the real browser code path (same clicks, typing, read-back) without a live site that can change or a Submit that could send anything. Library: [[lib-playwright]], [[lib-chrome-cdp]].

## tests/naukri_site.py — a fake naukri.com

- `NaukriSite`: a stateful route handler for `FixtureBrowser({"www.naukri.com": site})`. `site.add(job_id, state=..., flow=[...])` configures a job (`apply`, `company_site`, `applied`, `expired`) and its recruiter questions.
- Search pages (`-jobs-in-`) answer with `naukri_search.html`; job pages (`job-listings-...-<id>`) with `naukri_job.html` plus an injected `window.JOB`. The last answer POSTs to `/__applied`, after which the page shows "Applied"; an expired job redirects (302) to a search page.
- Switches: `search_body = LOGIN` (a login wall), `hang_search = True` (a page that never loads, for the idle timeout); `site.hits` lists every URL asked for.
- Used by [[Test suite#test_naukri_source.py]] and [[Test suite#test_naukri_flow.py]].

## tests/fixtures/*.html — the local pages

All made-up jobs and companies, rebuilt from DOM shapes read (read-only) on live sites. Each has an `<!-- EXTRA -->` slot for per-test markup.

| File | Simulates | Used by |
|---|---|---|
| `greenhouse_form.html` | a Greenhouse application form: text fields, react-select-like dropdowns, the phone country picker showing the calling code, a city field with late suggestions, checkboxes, a hidden file input. Submit behaviour by `window.SUBMIT_MODE`: `record` (default, nothing visible), `confirm` (thank-you page), `otp` (a security-code page, expected code configurable), `silent`. `window.MENUS_LATE_MS` and `window.buildSelect` simulate slow widgets. | [[Test suite#test_greenhouse_form.py]], [[Test suite#test_application_form.py]], [[Test suite#test_submit_flow.py]] (via `form_html`) |
| `portal_form.html` | a generic Lever / Ashby / Workable style form with one of every control: label-for and wrapping labels, tel, file, radio fieldset, native select, Ashby Yes/No `aria-pressed` buttons, a "geocoded" combobox that clears an unchosen value on blur, a field in an open shadow root, consent checkbox, optional fields; plus shapes seen on real Lever and Workable forms. Submit counts presses; `confirm` or `silent`. | [[Test suite#test_portal_form.py]], [[Test suite#test_portal_flow.py]] |
| `portal_hidden.html` | a SmartRecruiters-style posting whose form is hidden behind "I'm interested", with questions as sibling `<div>`s (no programmatic label) and a hint carrying a prompt-injection attempt. | [[Test suite#test_form_agent.py]], [[Test suite#test_portal_flow.py]] |
| `naukri_search.html` | a Naukri search results page reduced to the job-card markup (title, company, experience, location, tags, age). | [[Test suite#test_naukri_source.py]] (directly and via `NaukriSite`) |
| `naukri_job.html` | a Naukri job page and its question drawer, configured by `window.JOB` (`{id, title, state, flow}`); question types text, radio, checkbox, chips, upload; widgets render a beat after their question; closing the drawer sends nothing. | `NaukriSite` → [[Test suite#test_naukri_flow.py]] |

## Other in-file fakes worth knowing

- `FakeGmail` in `test_submit_flow.py` (queued security codes, receipts, health), reused by `test_portal_flow.py` ([[core-gmail]], [[Security codes]]).
- `FakeMailbox` in `test_tracker.py` (GmailReader's tracker calls over a list; counts body reads).
- `FakeClient` in `test_evals.py` (a LangSmith client for dataset creation).
- `FakeCreds` in `test_gmail_login.py` (Google OAuth credentials).

## Related

- [[Test suite]]
- [[Live tests]]
- [[Dependency injection]]
- [[Route interception]]
- [[Env isolation]]
- [[lib-pytest]]
- [[lib-playwright]]
- [[Ch02-tooling]]
- [[Ch12-browser-nodes]]
