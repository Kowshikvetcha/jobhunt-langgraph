# Code walkthrough: one job's journey

Read this when you want to understand how the pieces fit, before reading any
single file. It follows one job posting from "a company's job board" to
"qualified, fit 83/100", naming every function on the way. Concepts are
explained in [docs/learn/](learn/00-roadmap.md); decisions in
[docs/decisions/](decisions/README.md).

## 1. The 60-second version

```mermaid
flowchart LR
    subgraph discover["discover graph (M1)"]
        P[plan_sources] -- "Send x 115" --> F[fetch_source] --> C[collect] --> FIN1[finish]
    end
    subgraph triage["triage graph (M2)"]
        S[select_jobs] --> R[apply_rules] -- "Send x 36" --> A[assess_fit] --> RV[review] -- "Send x 22" --> J[judge] --> FIN2[finish]
    end
    DB[(state/jobhunt.db)]
    F -- "postings" --> DB
    DB -- "jobs to triage" --> S
    RV & J & FIN2 -- "verdicts" --> DB
```

- **discover** fetches ~115 public job boards and feeds **in parallel** and
  saves ~19,400 postings.
- **triage** cuts them down to a few dozen with **free rules first**, then
  asks an **LLM for facts** about fit, lets **code** compute the verdict, and
  asks a **second LLM (judge)** only about borderline cases.
- **application** (M3) runs one checkpointed thread per job attempt that
  **pauses for your decision** and is resumed by a later command.
- **answers** (M4), a subgraph inside each application, answers the posting's
  form from **your facts**, **your past answers** (LangGraph's Store) or a
  **judge-checked LLM proposal**, and asks you the rest **in one pause**.
- **tailor** (M5), a subgraph the application **calls** in parallel with
  answers, rewrites your résumé for the job: an LLM writes with **citations**,
  **code rules then a judge** check every claim, findings go back for one more
  round, and whatever still fails goes **back to your wording**. Then a PDF.
- **fill_form** (M6a) fills the real form in a headless browser from your
  approved answers, **reads every field back**, screenshots it and never
  submits; your approval covers the form as it was read back.
- **submit** (M6b) sends a LIVE application only when you approve it with
  `--submit`: gates first, a refill that must read back what you approved,
  the click recorded **before** it is made, and every unknown handed to you.
- **read_form** (M6c) reads the form of Lever, Ashby, Workable and other ATS
  from the page itself, so the answers subgraph gets the real questions; a
  **form agent** (`create_agent`, read-only tools) helps only where code
  cannot name a field, and a **hand-off** pause covers the forms you fill yourself.
- **Naukri** (M7) is searched in your logged-in Chrome by its own discover node
  (an idle timeout with heartbeats), and applied to after your approval: the
  recruiter's questions appear only after Apply, so they are answered only from
  what you approved, your facts or your saved answers; any other question
  closes the drawer before its Save and comes back to you.
- **tracker** (M8) reads your Gmail since its last run: rules ignore what is
  not about an application (never downloaded), an LLM sorts the rest **several
  emails per call**, every answer is checked against its own email, **code**
  ties each mail to your application, and each job's stage moves on.
- **the daily run** (M9) calls all of them in order every morning, within the
  day's caps, and never submits; the **web console** answers every pause in
  your browser through the same functions as the CLI.
- The graphs never call each other. **They share the database.** That keeps
  each one replaceable, and that is why the CLI can run them separately.

## 2. The layers

| Layer | Where | What it owns |
|---|---|---|
| Interfaces | [cli.py](../src/jobhunt/cli.py), Studio via [langgraph.json](../langgraph.json) | parse options, build the run's context, stream progress, print results |
| Graphs | [discover/](../src/jobhunt/discover/), [triage/](../src/jobhunt/triage/), [apply/](../src/jobhunt/apply/), [answers/](../src/jobhunt/answers/) | `state.py` (shapes), `nodes.py` (steps), `graph.py` (wiring and policies) |
| Domain code | `discover/sources/`, `triage/rules.py`, `triage/verdict.py`, `triage/prompts.py`, `answers/resolvers.py`, `answers/questions.py` | plain Python with no LangGraph in it: fetchers, gates, scoring, prompts, answer rules |
| Core services | [core/](../src/jobhunt/core/) | settings, env isolation, models, budget, HTTP, databases, privacy |
| Storage | `state/` (gitignored) | `jobhunt.db` (domain record), `checkpoints.db` (application threads), `store.db` (answer bank), `http_cache.db`, `llm_cache.db` |

Rule of thumb: **graph files decide the order of things; domain files decide
what each thing does.** You can unit-test a gate or a fetcher without any graph.

## 3. Dependency injection: how a node gets what it needs

A node never imports a model, a database or an HTTP client. It asks the run's
**context**:

```python
async def fetch_source(task, runtime: Runtime[AppContext]):
    services = await get_services(runtime)   # settings, models, budget, jobs, triage
    http = await get_http(runtime)           # the run's HTTP client
```

- [core/context.py](../src/jobhunt/core/context.py): `AppContext(mode, services, http)`
  is declared as the graph's `context_schema`. The CLI passes one per run:
  `graph.astream(inputs, context=AppContext(services=..., http=...))`.
- [core/services.py](../src/jobhunt/core/services.py): `build_services()`
  activates the project's own `.env`, loads settings, opens the databases and
  builds the model registry and the budget.
- Tests pass fake models and a fake network through the same context. Studio
  passes no context, so `get_services` and `get_http` build defaults.

## 4. Discover: from a job board to the database

Command: `uv run jobhunt discover` → `cli.discover()`.

1. **The CLI** opens `HttpClient.from_settings(...)` and streams
   `discover.graph` with `max_concurrency=16`.
2. **`plan_sources`** ([discover/nodes.py](../src/jobhunt/discover/nodes.py))
   calls `registry.plan()`, which:
   - syncs `data/boards.json` into the `boards` table (`JobsRepo.sync_curated`);
   - adds the discovered boards that are still active;
   - adds the 3 feeds;
   - orders everything round-robin by ATS (`interleave`).

   It returns `{"run_id", "round": 0, "sources": [...]}`.
3. **`dispatch`** (a conditional edge) returns one `Send("fetch_source",
   FetchTask)` per source. They all run in the same super-step.
4. **`fetch_source`** handles one source:
   - It calls `BOARD_FETCHERS["greenhouse"](http, "acme", opts)`
     ([sources/boards.py](../src/jobhunt/discover/sources/boards.py)).
   - That calls `get_json()`, which calls `HttpClient.get()`
     ([core/http.py](../src/jobhunt/core/http.py)). `get()` checks the SQLite
     cache, waits for that host's politeness gap, does the request, and maps
     429/5xx to `TransientHTTPError`.
   - The JSON is normalised into `Posting` dicts.
   - `JobsRepo.upsert_postings()` ([core/jobs.py](../src/jobhunt/core/jobs.py))
     writes `jobs` and `job_texts` with an idempotent
     `INSERT ... ON CONFLICT ... RETURNING`.
   - It returns **one small record**: `{"results": [{status, jobs_seen,
     jobs_new, ...}]}`. Job text never enters graph state.
5. **Failures:**
   - 404 → caught in the node → `not_found` record.
   - 429/5xx/timeout → `RetryPolicy` retries.
   - Anything else, or retries exhausted → the `error_handler` `fetch_failed`
     returns an `error` record and `goto="collect"`.
6. **The `results` reducer** (`Annotated[list, operator.add]` in
   [discover/state.py](../src/jobhunt/discover/state.py)) concatenates all the
   records.
7. **`collect`** runs once after every task (the super-step barrier):
   - `JobsRepo.record_round()` writes `source_runs` (health) and updates board
     failure streaks;
   - `registry.find_candidates()` looks for links to unknown boards in the new
     postings;
   - it sets `round=1`, and `dispatch` fans out again over the candidates.
8. **`finish`** builds the summary and writes `discover_runs`.

## 5. Triage: from 19,400 postings to ~20

Command: `uv run jobhunt triage` → `cli.triage()`. It compiles
`triage.build()` with `cache=SqliteCache("state/llm_cache.db")`.

1. **`select_jobs`** ([triage/nodes.py](../src/jobhunt/triage/nodes.py)):
   - builds `GateConfig.from_settings()` ([triage/rules.py](../src/jobhunt/triage/rules.py)),
     which compiles every regex once;
   - loads the masked profile (`triage/profile.py`);
   - computes the **verdict stamp**, `triage_version(settings, PROMPT_VERSION,
     profile hash)`;
   - asks `TriageStore.candidates()` ([core/triage_store.py](../src/jobhunt/core/triage_store.py))
     for jobs never triaged, still pending, or decided under another stamp;
   - runs `title_gate()` on each and saves the skipped ones.
2. **`route_jd`**: SmartRecruiters and Breezy list jobs without descriptions,
   so their jobs fan out to `fetch_jd`, which saves the text.
3. **`apply_rules`** runs `_evaluate_batch()` in a worker thread:
   - `gather_evidence()` (work mode, required years, keyword score), then
     `gate()` (location, sponsorship, years, score floor, leadership, staffing);
   - skip and needs_me verdicts are saved;
   - jobs that pass are saved as `pending / awaiting_llm` and become `FitTask`s.
4. **`route_fit`**, then **`assess_fit`** per job:
   - **pure**: it reads the job and profile, calls the model, returns;
   - `budget.atrack("fast")`, then
     `achat("fast").with_structured_output(FitAssessment)` with
     `fit_messages()` ([triage/prompts.py](../src/jobhunt/triage/prompts.py));
   - `CachePolicy(fit_cache_key)` skips the call entirely when the same
     question was asked before;
   - `BudgetExceeded` is *raised*, so it is never cached, and `assess_failed`
     records the job as `pending`.
5. **`review`** turns each assessment into a verdict, in code:
   - `fit_score()` and `llm_outcome()` ([triage/verdict.py](../src/jobhunt/triage/verdict.py))
     give qualified, skipped or borderline;
   - borderline jobs become `JudgeTask`s;
   - the rest are saved (`TriageStore.update_llm`).
6. **`route_judge`**, then **`judge`** per borderline job (role `judge`, same
   `RUBRIC`, also cached); **`finish`** saves the judged verdicts and the summary.

To see the result for one job: `uv run jobhunt show <id>` prints its rule
evidence, each requirement with the profile evidence, and the judge's reasoning.

## 6. Application: from a verdict to your decision (M3)

Command: `uv run jobhunt apply --top 3`, later `approve <#>` — **separate
processes**, connected only by `state/checkpoints.db` and the `applications` table.

1. **`cli.apply`** picks qualified jobs without an application
   (`ApplicationStore.candidates`) within today's cap, and for each calls
   `driver.start()` ([apply/driver.py](../src/jobhunt/apply/driver.py)) inside
   `open_graph()` (the graph compiled with `AsyncSqliteSaver`).
2. **`driver.start`** creates the row (`ApplicationStore.create`: attempt `n`,
   thread `job:<id>:<n>`; the unique index refuses a second open attempt) and
   `_run()`s it: take the lease → `graph.ainvoke(..., durability="sync")` →
   copy the thread's position from `aget_state()` into the row → release.
3. **The graph** ([apply/nodes.py](../src/jobhunt/apply/nodes.py)):
   `load_job` → `route_after_load` (qualified → `["tailor", "read_form"]`, else
   `review` pauses) → `read_form` → `answers` (M6c) → the join
   `add_edge(["tailor","answers"], "fill_form")` →
   `fill_form` (M6a, section 9) → `prepare` builds the packet and its hash → **`approve`** calls
   `interrupt(payload, response_schema=Decision)`: the thread is saved and the
   process exits.
4. **`jobhunt pending`** reads waiting rows (SQL only). **`jobhunt approve 1`**
   reads the payload from the checkpoint (`waiting_payload`), shows it, then
   `driver.decide()` resumes with `Command(resume={"decision", "note",
   "packet_hash"})`. `approve` re-runs from its first line; `interrupt()` now
   returns the validated `Decision`.
5. **`submit`** checks the approval's packet hash and that both the thread and
   the run are `live` (never, in M3) → `approved_dry_run`; **`record`** writes
   the outcome to the row.

If a node crashed: `jobhunt continue <#>` (`ainvoke(None, ...)`). To look back:
`jobhunt history <#> [--at <checkpoint>]` (read-only time travel).

## 7. Answers: from a form to one list of questions (M4)

`answers` is a **subgraph**: `apply/graph.py` adds
`build_answers().compile()` as the node `"answers"`, in parallel with `tailor`.
It reads `job_id`, `job`, `channel` from the application state and writes back
only `answers` (its input/output schemas). `open_graph()` compiles the
application with the checkpointer **and** the Store (`open_store()`:
`AsyncSqliteStore` on `state/store.db`, embedding the `question` field).

1. **`collect_questions`** ([answers/nodes.py](../src/jobhunt/answers/nodes.py))
   calls `fetch_questions()` ([answers/questions.py](../src/jobhunt/answers/questions.py)):
   Greenhouse publishes each form as JSON (`parse_greenhouse`: custom questions
   and self-identification questions); other ATS get `standard_questions()`
   until the browser reads their forms (M6).
2. **`route_questions`** returns one `Send("resolve", ResolveTask)` per question.
3. **`resolve_question`**, per question, never pausing:
   - `resolve()` ([answers/resolvers.py](../src/jobhunt/answers/resolvers.py))
     answers from `data/facts.toml` (loaded by `facts_for()`, cached by file
     time): identity, current job, years and skills, notice, legal (by the
     job's country), salary (exactly one fact), self-identification (or
     decline), files and acknowledgements. It returns `Resolved`, `Ask` (with
     `sensitive`) or `None`;
   - else `bank.lookup()` ([answers/bank.py](../src/jobhunt/answers/bank.py)):
     the exact key, or (non-sensitive only) a search hit above 0.85 that
     passes `compatible()`;
   - else, non-sensitive only: `fast` proposes (`Proposal`, from the masked
     profile) and `judge` checks (`AnswerCheck`); only a confirmed proposal is used;
   - `_finalize()` fits the answer to the options with `match_option()`; what
     fits none becomes `ask` (required) or `skip` (optional).
4. **`ask_you`** runs once after every task: if anything is `ask`, it calls
   `interrupt({"kind": "questions", ...}, response_schema=QuestionsReply)` and
   loops with per-question errors until every answer fits. The parent thread
   pauses: the row says `waiting_kind = "questions"`.
5. **`jobhunt answer 1`** shows the questions (`_print_payload`) and calls
   `driver.answer_questions()`, which resumes the **parent** thread with
   `Command(resume={"answers": {...}})`. `jobhunt reject 1` resumes with
   `abandon: True`.
6. **`save`** writes your answers to the bank (`bank.save`, key = hash of the
   question) and returns `{"answers": {status, source, counts, items}}`.
   `prepare` puts a summary of every item into the approval packet (and so into
   its hash); `route_after_prepare` sends an abandoned attempt to `record`.

## 8. Tailor: from your master résumé to a checked PDF (M5)

`tailor` is a **subgraph called from a node**: the application's `tailor` node
([apply/nodes.py](../src/jobhunt/apply/nodes.py)) runs
`tailor_graph.ainvoke({"job_id", "job"})` and maps the result back into
`{"tailored": ..., "events": [...]}`. The two graphs share no keys; the run's
context and checkpointer reach the child on their own. `uv run jobhunt tailor
<job id>` runs the same compiled graph alone, with no thread.

1. **`load_master`** ([tailor/nodes.py](../src/jobhunt/tailor/nodes.py)) reads
   `data/resume_source.md` (`load_master_text`) and builds the **masked view**
   (`master_view` in [tailor/resume.py](../src/jobhunt/tailor/resume.py)):
   ids `s1`, `r1`, `r1.b1`..., private values as `[private-N]` (`core.pii.Masker`),
   the header left out. Then the rules from
   [tailor/select.py](../src/jobhunt/tailor/select.py): `top_keywords` from
   the stored JD, `select_projects` (specific tag, max 2), `stack_line`,
   `coverage` before. No LLM wanted or possible → `compose` with the baseline;
   no master résumé → `END` with status `missing`.
2. **`rewrite`** (role `smart`) sends `rewrite_messages()`
   ([tailor/prompts.py](../src/jobhunt/tailor/prompts.py)): the trimmed JD,
   the keywords, the masked master; from round 2, its previous draft and the
   findings. Structured output `Draft`: every bullet with `sources`.
   `_draft_from()` gives each bullet an id (`r1.d1`...).
3. **`check`** runs `check_draft()` ([tailor/checks.py](../src/jobhunt/tailor/checks.py)):
   structure, same-role citations, numbers, tech terms in the cited bullets,
   job keywords present in the résumé, placeholders, length. Only if that
   finds nothing does the `judge` see `check_messages()` (each item with its
   cited lines) and return `FactCheck`; a missing verdict is a failure.
4. **`route_after_check`**: no findings → `compose`; findings and
   `round < max_rounds` → `rewrite`; otherwise `compose`.
5. **`compose`** (no I/O): the draft with `repair()` applied — failing items
   back to the bullets they cited, roles topped up to their minimum — or
   `baseline_final()` if there is no draft. Status `tailored`,
   `tailored_with_reverts` or `baseline`.
6. **`render`** rebuilds the Masker from the file (same order, same
   placeholders), unmasks, writes `First_Last_Company.{md,html,diff}` into
   `state/artifacts/resumes/<job>/<hash>/`, prints the PDF with headless
   Chrome (`render_pdf` in [tailor/render.py](../src/jobhunt/tailor/render.py),
   compact layout only if it saves a page), and returns `tailored`: status,
   file, SHA-256, pages, checks per round, coverage before → after, and every
   bullet with the lines it came from. `prepare` puts it in the packet, so the
   approval covers that exact file; `jobhunt review <#>` shows the changes
   (`_print_resume` in [cli.py](../src/jobhunt/cli.py)).

## 9. Fill form: from approved answers to a form you can see (M6a)

`fill_form` ([apply/nodes.py](../src/jobhunt/apply/nodes.py)) runs after the
join and before `prepare`, never inside the approval pause.

1. **When not to fill**: answers abandoned → `skipped`; channel `handoff` →
   `handoff` (M6c, you apply); another ATS whose form was not read →
   the reading's status; no tailored PDF or no board/job id → `blocked`.
   These are data in the packet, not errors.
2. **The plan**: `form_plan()` ([apply/form.py](../src/jobhunt/apply/form.py))
   turns answer items with status `ok` into `FieldPlan`s: the résumé field
   gets the tailored PDF, `phone` and `location` get their own kinds, and
   non-required self-identification is `voluntary`.
3. **The page**: `async with services.browser.page()`
   ([core/browser.py](../src/jobhunt/core/browser.py)) takes
   `state/browser.lock`, starts a headless Chrome (`launch`) or opens a tab in
   the automation Chrome (`attach`), and closes it after. `BrowserBusy` /
   `BrowserUnavailable` stop the run (`jobhunt continue` retries).
4. **The fill** (on other ATS, the same steps in `portal.fill_form()`, section
   11; `channels.target()` picks the module): `greenhouse.fill_form()`
   ([apply/channels/greenhouse.py](../src/jobhunt/apply/channels/greenhouse.py))
   opens `form_url(token, job_id)`, refuses a redirect off greenhouse.io, and
   per kind: `fill_text`, `pick` (react-select: open, filter, click the
   `match_option` option), `pick_many` (checkboxes), the phone's Country
   picker then the number, `pick_location` (click a geocode suggestion chosen
   by `place_score`), `upload`. Then it waits `READBACK_SETTLE_MS`, reads
   every field back (`_read_back`; an error counts as wrong), runs
   `unfilled_required()` for required controls outside the plan, and takes a
   full-page screenshot. It never clicks submit.
5. **The report** goes into state as `form` (paths relative to the repo root;
   a `snapshot()` of screenshot + HTML for anything but `filled`).
   `prepare` puts `packet_form(form)` — each field's wanted and read-back
   value — into the packet and its hash. `jobhunt review <#> --open` shows the
   table (`_print_form` in [cli.py](../src/jobhunt/cli.py)) and opens the
   screenshot.

## 10. Submit: sending at most once (M6b)

`submit` and `check_sent` live in [apply/submit.py](../src/jobhunt/apply/submit.py);
the attempt rows in [core/attempts.py](../src/jobhunt/core/attempts.py).

1. **`jobhunt apply <job> --live`** starts a thread with `mode = "live"` in its
   state (and on the applications row).
2. **`jobhunt approve <#> --submit`** (`_decide` in [cli.py](../src/jobhunt/cli.py))
   shows the packet with a LIVE banner, asks you to type the company name,
   and calls `driver.decide(..., allow_submit=True)`: the run's
   `AppContext.allow_submit` is True for this run only.
3. **`submit`, first lines**: dry-run thread or run → `approved_dry_run`.
   Otherwise read this application's last attempt
   (`attempts.latest_for_application`): a recorded click → `unconfirmed`
   (never clicked twice); `confirmed` → `submitted`; its own `started` →
   closed `not_sent`.
4. **Gates**: `allow_submit`, `[submit] enabled`, the approved form `filled`,
   the résumé file's hash, `open_blockers()` ≤ `max_open_blockers`,
   `already_applied()`, `gmail.health()`. Any failure → `refused` /
   `not_submitted` / `submit_disabled`, and no attempt row.
5. **Claim**: `attempts.expire_stale()`, then `attempts.claim()` — the
   partial unique index refuses a second blocking attempt (`AttemptBlocked`).
6. **`_fill_and_click`**: in one page (`browser.page(headless=submit_headless)`)
   refill with `greenhouse.fill_form`, `compare_readback()` against the
   packet's form; a difference → `finish(not_sent)`, outcome `changed`, and
   `route_after_submit` goes back to `fill_form` → `prepare` → `approve`.
   Else `submit_button()` (still before the click), **`mark_clicked()`**,
   click, `wait_outcome()`; on a code page `_wait_for_code()` polls
   `gmail.security_code()` and `enter_code()` types it. Then `finish()` as
   `confirmed` or `submit_unconfirmed` (every error after the click lands
   here), with a screenshot.
7. **`check_sent`** pauses for an unconfirmed submit; `jobhunt sent <#>
   confirmed|not_sent` (`driver.answer_sent`) resumes it, and `record`
   writes your answer to the attempt (`attempts.resolve`).

## 11. Other ATS forms: read from the page, the form agent, the hand-off (M6c)

`read_form` and `handoff` are in [apply/nodes.py](../src/jobhunt/apply/nodes.py);
the reader and filler in [apply/channels/portal.py](../src/jobhunt/apply/channels/portal.py);
the agent in [apply/form_agent.py](../src/jobhunt/apply/form_agent.py).

1. **`load_job`** sets `channel`: `greenhouse`, one of `portal.PORTAL_ATS`
   (lever, ashby, workable, smartrecruiters, recruitee, breezy), or `handoff`.
2. **`read_form`** runs beside `tailor`. For a portal ATS: `portal.form_url(job)`,
   `allowed_hosts()` (the posting's site + the ATS's domains), then in one page
   `portal.read_form()`: `open_form()` (goto, host check, `wait_fields()`),
   a deterministic reveal when ONE "Apply" button hides the form,
   `bot_check()` / `password_field()` (→ hand-off), `combobox_options()` for
   read-only comboboxes, and `ENUMERATE_JS` via `find_form_target()` (the page
   or a same-site iframe). Status `read`, or `incomplete` when there are no
   fields or a required field has no name.
3. **`_read_with_agent`** (only if `incomplete`): `form_agent.read()` builds
   `create_agent` with `list_fields`, `field_text`, `reveal_form`,
   `ToolStrategy(FormReading)`, the call limits and `stay_on_site`; runs it
   with `context=FormAgentContext(page=...)` and `durability="exit"`; then
   `check_reading()` keeps only labels made of snippets shown for that field.
   Budget under `[form_agent] role`.
4. **The reading** goes into state (`reading`: status, url, reveal, allowed
   hosts, fields without page selectors, `questions_from(fields)`, the agent's
   report). `handoff`/`refused` set `channel = "handoff"`.
5. **`answers`** (`collect_questions` in
   [answers/nodes.py](../src/jobhunt/answers/nodes.py)): a `read` reading's
   questions (ids = field keys, `from_page`); none for a hand-off.
6. **`fill_form`** and **`submit`** call `channels.target(state, facts)`: the
   portal module, the reading's URL, `allowed`, `reveal` and `phone_intl`.
   `portal.fill_form()` re-opens the form (clicking the same reveal), writes
   each plan item BY KEY (`write()`: radios, selects, Yes/No buttons, a
   checkbox, comboboxes chosen from suggestions, files), enumerates again,
   reads everything back (`read()`, `matches()`), reports required fields
   outside the plan. Submit uses `find_submit()` / `wait_outcome()`.
7. **`handoff`** (after `prepare`, when the form is `handoff`) pauses with the
   tailored résumé; `jobhunt done <#> applied|skipped` (`driver.answer_handoff`)
   resumes it, and `record` → `_record_handoff()` → `attempts.record_manual()`.

## 12. Naukri: a search in your browser, and an Apply after your approval (M7)

The scan is in [discover/sources/naukri.py](../src/jobhunt/discover/sources/naukri.py)
and `scan_site` ([discover/nodes.py](../src/jobhunt/discover/nodes.py)); the
drawer in [apply/channels/naukri.py](../src/jobhunt/apply/channels/naukri.py);
the protocol in `_apply_on_naukri` ([apply/submit.py](../src/jobhunt/apply/submit.py)).

**Discover** (`jobhunt discover`, `[naukri] enabled`):

1. **`plan_sources`** adds `site:naukri` (`registry.site_source`), and
   **`dispatch`** sends it to `scan_site` while boards and feeds go to
   `fetch_source`: one fan-out, two nodes, each with its own policies.
2. **`scan_site`** opens our tab in your automation Chrome
   (`browser.page(attach=True)`) and calls `naukri.scan()`:
   `search_urls()` (keywords x cities, `experience`, `jobAge`), `rotate()` by
   day of year, `pages_per_run`; per page: `goto` → `page_problem()` (login
   page, bot check: stop with the reason) → `parse_cards()` (the ported
   `_CardParser`, ages incl. weeks and months, `posted_at` as a date) → fresh
   cards only → `JobsRepo.text_lengths()` → known postings refreshed, new ones
   opened (`open_posting()`: `job_page()` + `read_jd()`) up to
   `max_new_per_run` → `upsert_postings()` per page. A new posting is saved
   only with its description.
3. **Progress:** `runtime.heartbeat()` after each page (the node's
   `TimeoutPolicy(idle_timeout=..., refresh_on="heartbeat")`) and
   `runtime.stream_writer({...})`, which the CLI prints from
   `stream_mode=["updates", "custom"]`.

**An application** (`jobhunt apply naukri:<id> [--live]`):

1. **`load_job`**: `ats == "naukri"` → channel `naukri`.
2. **`read_form`** → `_read_naukri()`: the job page in your Chrome →
   `job_page()`: `apply` → a reading with the questions met in earlier tries
   (none at first) and a screenshot; `company_site` / `applied` → channel
   `handoff` with the reason (nothing clicked); `closed` → the thread will end
   `posting_closed`; a login page or bot check → the run stops.
3. **`answers`**: `collect_questions` takes `reading["questions"]`
   (`question_source`: "Naukri's drawer").
4. **`fill_form`**: form `ready` with `NAUKRI_NOTE` (what Approve will do);
   **`prepare`** and **`approve`** as for any form.
5. **`submit`** (live, `approve --submit`): the M6b gates (no Gmail gate),
   `claim`, then `_apply_on_naukri()`: `reread()` (must offer Apply) →
   `mark_clicked` → `click_apply()` → `run_drawer(page, answer, ...)`.
   `run_drawer` loops: `wait_next()` (the first NEW recruiter message, stable
   for two polls) → the résumé step (`set_input_files`, the tailored PDF) or
   `answer(question)` from `_drawer_answerer()` (your approved answer to that
   question → `rules_then_bank()`; never an LLM) → `write()` → `landed()`
   (read back) → `click_save()`; an optional question nothing answers is
   skipped.
6. **The end:** "Applied to ..." (or the page's Applied badge) → `confirmed`.
   Stopped before a Save → `reread()`: offers Apply → `attempts.withdrawn()`;
   if the stop was a question nothing may answer → outcome `new_questions`,
   the question joins `reading`, and `route_after_submit` → **`answers_again`**
   (the same subgraph, a second node) → `fill_form` → `prepare` → `approve`.
   Anything unclear → `submit_unconfirmed` → `check_sent`.

## 13. Tracker: from your inbox to where each job stands (M8)

Command: `uv run jobhunt track` → `cli.track()` streams
[tracker/graph.py](../src/jobhunt/tracker/graph.py) with
`stream_mode=["updates", "custom"]` and `max_concurrency = [tracker] max_concurrency`.

1. **`fetch_mail`** ([tracker/nodes.py](../src/jobhunt/tracker/nodes.py)):
   `MailStore.cursor()` (the newest mail the last run read; else
   `lookback_days`), `GmailReader.list_since()` (newest first, so reversed:
   oldest first), skip known ids, cap `max_messages`, `GmailReader.meta()` for
   each (sender, subject, snippet; no body), `MailStore.add()` (status `new`).
2. **`screen`**: `rules.screen()` per new mail (ignored subjects, ATS senders,
   a company you applied to, job words) → `ignored` or `pending`; then all
   pending mail (this run's and earlier ones') cut into batches of `batch_size`.
3. **`route_classify`**: one `Send("classify", {ids})` per batch.
4. **`classify`** (one batch): `GmailReader.body()` for each, `prompts.excerpt()`
   (masked: `masker_for()` over `data/private_values.txt`, every address,
   phone numbers), one `with_structured_output(MailBatch)` call,
   `prompts.check()`; failed answers asked again alone; `MailStore.classified()`
   or `set_status("unclassified")`. `BudgetExceeded` → the rest stays pending;
   a failed batch → `classify_failed` (pending, the run goes on).
5. **`match`**: `MailStore.to_match()` (sorted, not tied to a job, not
   recruiter mail) × `MailStore.candidates()` (your applications, sent ones
   first) → `rules.match()` → `MailStore.matched()` + `advance()` (the stage
   from `rules.STAGE`, forward only), or `unmatched()` with the reason.
6. **`finish`**: the summary and `finish_run()` (where the next run starts).

`jobhunt mail list` / `mail link <mail> <job>` / `progress` read and fix the
same tables ([core/mail_store.py](../src/jobhunt/core/mail_store.py)).

## 14. The daily run and the web console (M9)

**`jobhunt run`** → `cli.run()` → `runner.run_daily()` ([runner.py](../src/jobhunt/runner.py)):

1. takes `state/runner.lock` (`FileLock`; another run → `RunnerBusy`);
2. for each name in `[runner] steps`: `_one()` runs `STEPS[name](ctx, report)`
   under `asyncio.wait_for(step_minutes)`; a failure or timeout becomes the
   report's status and problems, and the next step runs:
   - `step_discover`: `chrome_ready()` if Naukri is on (else `include_sites=False`
     and a problem), then the discover graph; a `site:` error is a problem;
   - `step_triage`: the triage graph with its `SqliteCache`;
   - `step_continue`: `applications.stuck()` → `driver.continue_()` (no submit permission);
   - `step_apply`: per channel, `[caps]` − `opened_today_by_channel()` →
     `applications.candidates(left, channel)` → `driver.start(..., [runner] mode)`;
   - `step_requests`: `open_requests()` → `driver.apply_request()` (a live
     approval raises `LiveNeedsYou`) → `finish_request()`;
   - `step_track`: the tracker graph, if Gmail is configured;
3. `waiting_counts()`, `write_status()` (state/run_status.json + history),
   `toast_text()` → `notify.toast()`; exit code 1 on problems.

**`jobhunt console`** → uvicorn (127.0.0.1, no reload) → `web.app.create_app()`
([web/app.py](../src/jobhunt/web/app.py)):

- `local_only` middleware (Host), `checked_form()` (token, Origin) on every POST;
- `/` and `/apps` read the applications table; `/app/{id}` reads the row and
  `aget_state(...).interrupts` and renders [templates/app.html](../src/jobhunt/web/templates/app.html)
  by the pause's kind;
- POST `/app/{id}/decide|answer|done|sent|continue` → `schedule()` →
  `resume_later()` as a background task: the driver call; `Busy` → queue the
  request (`queue_request`), unless it is a live approval;
- `/track/stream` streams the tracker (SSE); `/artifacts/...` serves screenshots
  and résumés from `state/artifacts` only.

**`jobhunt schedule`** prints the `schtasks` line for
[scripts/jobhunt_daily.cmd](../scripts/jobhunt_daily.cmd).

## 15. Evaluations (M10)

`jobhunt eval [fit|answers|mail]` → `cli.eval_cmd()` → `evals.harness.run_suite()`
([evals/harness.py](../src/jobhunt/evals/harness.py)):

1. `load_cases()` reads the suite's file in `samples/`; `make_target()`
   ([evals/suites.py](../src/jobhunt/evals/suites.py)) builds the target over the
   fictional profile: `triage.evaluation.assess_case`,
   `answers.nodes.propose_and_check` (+ option fitting), or, for mail,
   `tracker.nodes.sort_texts` run in batches first (once per repetition) and
   looked up per case;
2. local: `to_examples()` + `aevaluate(..., upload_results=False,
   disable_evaluator_tracing=True)` with the target run under
   `tracing_context(enabled=False)`; `--langsmith`: `sync_dataset()` +
   `aevaluate(data="jobhunt-<suite>", client=make_client(...))`;
3. rows (outputs, scores per evaluator), `_summary()` with the suite's summary
   evaluators, `compare()` with the last saved run, saved in
   `state/evals/<suite>/<time>.json`; `_print_eval()` shows the table.

## 16. Cross-cutting pieces

| Concern | Code | One-line idea |
|---|---|---|
| Settings | [core/settings.py](../src/jobhunt/core/settings.py) | `config/*.toml` (public, neutral) merged with `data/*.toml` (private), validated by pydantic |
| Own environment | [core/env.py](../src/jobhunt/core/env.py) | reads only the project's `.env`; inherited provider variables are removed |
| Model roles | [core/models.py](../src/jobhunt/core/models.py) | nodes ask for `fast` / `smart` / `judge`; `init_chat_model("provider:model")` builds them |
| Budget | [core/budget.py](../src/jobhunt/core/budget.py) | counts tokens with a LangChain callback, prices them per role, hard stop per day |
| Privacy in git | [scripts/pii_guard.py](../scripts/pii_guard.py) | pre-commit: blocks `data/`, `state/`, `.env`, private values, real emails |
| Privacy in traces | [core/tracing.py](../src/jobhunt/core/tracing.py) | LangSmith only through an anonymizer built from `data/private_values.txt` |
| Privacy in prompts | [triage/profile.py](../src/jobhunt/triage/profile.py), [core/pii.py](../src/jobhunt/core/pii.py) | the profile is minimised and masked before any LLM call; text an LLM rewrites uses numbered placeholders (`Masker`) restored locally; `data/facts.toml` never goes to an LLM |
| Schema changes | [core/db.py](../src/jobhunt/core/db.py) | numbered migrations, version in `PRAGMA user_version` |
| Live submits | [core/attempts.py](../src/jobhunt/core/attempts.py) | write-ahead attempt rows on a `synchronous=FULL` connection; SQLite refuses a second blocking attempt per job |
| Gmail | [core/gmail.py](../src/jobhunt/core/gmail.py) | a health gate before submits; security codes anchored after "security code", company-checked; the tracker's reads (metadata first, a body on request, one client per thread) |
| The form agent | [apply/form_agent.py](../src/jobhunt/apply/form_agent.py) | the one agent: read-only tools, structured answer of keys and snippet ids, every claim checked; only where code cannot read a form |
| The browser | [core/browser.py](../src/jobhunt/core/browser.py) | one page per node, behind a cross-process lock; launch or CDP attach (Naukri always attaches); snapshots on failure |

## 17. How it is tested

- **No network, no cost:** [tests/http_fakes.py](../tests/http_fakes.py)
  (`Routes` behind `httpx.MockTransport`) and [tests/fakes.py](../tests/fakes.py)
  (`RoutedFakeChatModel` answers by the job title in the prompt, because
  parallel tasks call the model in no fixed order).
- **Graph tests:** run the compiled graph end to end and assert verdicts,
  database rows, cache hits and retry counts
  ([test_discover_graph.py](../tests/test_discover_graph.py),
  [test_triage_graph.py](../tests/test_triage_graph.py),
  [test_application.py](../tests/test_application.py),
  [test_answers_flow.py](../tests/test_answers_flow.py),
  [test_tailor_graph.py](../tests/test_tailor_graph.py)). Every step of an
  application test opens a new graph and checkpointer, like a new process.
- **Browser tests:** `FixtureBrowser` ([tests/browser_fakes.py](../tests/browser_fakes.py))
  runs real headless Chrome and answers every request from
  [tests/fixtures/greenhouse_form.html](../tests/fixtures/greenhouse_form.html)
  (`page.route`), so the filler runs unchanged against a copy of the live DOM
  ([test_greenhouse_form.py](../tests/test_greenhouse_form.py),
  [test_application_form.py](../tests/test_application_form.py),
  [test_submit_flow.py](../tests/test_submit_flow.py): the fixture's Submit
  button can confirm, ask for a code, or stay silent), and other ATS forms
  from [portal_form.html](../tests/fixtures/portal_form.html) (one of every
  control, plus the shapes found on real Lever and Workable forms) and
  [portal_hidden.html](../tests/fixtures/portal_hidden.html) (a form behind
  a button, with an injection attempt): [test_portal_form.py](../tests/test_portal_form.py),
  [test_portal_flow.py](../tests/test_portal_flow.py). Naukri (M7):
  [tests/naukri_site.py](../tests/naukri_site.py) is a fake naukri.com (search
  pages, job pages that remember an application, a scripted question drawer
  built from Naukri's own markup) for [test_naukri_source.py](../tests/test_naukri_source.py)
  and [test_naukri_flow.py](../tests/test_naukri_flow.py). Skipped
  where Chrome is not installed.
- **Agents:** `FormReaderModel` (tests/fakes.py) is a fake model that decides
  from the tool results it gets, so a test does not depend on snippet
  numbering; `behaviour=` makes it obey an injection, invent fields, call a
  missing tool or loop ([test_form_agent.py](../tests/test_form_agent.py)).
- **The tracker:** a fake mailbox (counts body downloads) and `MailReaderModel`
  (tests/fakes.py), a fake that sorts each email from its own text and can
  leave one out, invent a quote or swap two answers
  ([test_tracker.py](../tests/test_tracker.py)).
- **The daily run and the console:** [test_runner.py](../tests/test_runner.py)
  (every step, caps across runs, a failing step, a timeout, the lock, Naukri
  without Chrome, continue, the queue) and [test_console.py](../tests/test_console.py)
  (FastAPI's `TestClient`: pages, every decision, the token/Origin/Host checks,
  a live approval's two acts, busy → queued, files, SSE).
- **Evaluations:** [test_evals.py](../tests/test_evals.py) runs every suite
  through the real harness with fake models whose answers are known (a planted
  mistake, a judge that lets a guess through), checks each metric, the saved
  runs and their comparison, and fails if a local run makes any network request.
- **Offline embeddings:** `BagOfWordsEmbeddings` (tests/fakes.py) hashes words
  into a vector, so the Store's search works with no network.
- **Spikes** ([scripts/spikes/](../scripts/spikes/)): small scripts that pin
  how LangGraph behaves (retries, error handlers, cache) before code depends
  on it.
- **Live:** `pytest -m live` makes one real call per model role and runs the
  labelled triage set. `jobhunt eval-triage` runs the same set from the CLI.

## 18. Where to change things

| You want to... | Change | And then |
|---|---|---|
| add a job source | a function returning `list[Posting]` + one line in `BOARD_FETCHERS` / `FEED_FETCHERS` | a test like `test_sources.py` |
| tune a gate | `data/preferences.toml` `[triage.gates]` | nothing: the verdict stamp changes, so the next triage re-checks everything (LLM answers from cache) |
| change a threshold | `data/preferences.toml` `[triage.llm]` | same as above |
| swap a model | `data/models.toml` `[roles.judge] model = "provider:model"` | `pytest -m live`, `jobhunt eval-triage` |
| change a prompt | `triage/prompts.py`, **bump `PROMPT_VERSION`** | `jobhunt eval fit` before a real run |
| change an answer or mail prompt, or a model role | `answers/prompts.py`, `tracker/prompts.py`, `data/models.toml` | `jobhunt eval answers` / `jobhunt eval mail`: flipped cases are listed |
| how date questions are answered | `data/facts.toml` `[work]`: `notice_days` (start / joining date), `available_days` ("Date Available", interview availability), `last_working_days` (LWD, moved to a weekday); relative answers in `answers/dates.py` | `pytest tests/test_answers_dates.py` |
| add an evaluation case | a line in `samples/evals/*.jsonl` (fictional, example.com addresses) | `jobhunt eval <suite>` |
| change a fact (notice, salary, skill years) | `data/facts.toml` | nothing: the next form reads it (facts come before the bank) |
| correct a saved answer | `jobhunt answers add "<question>" "<answer>"` (same question = same key) | `jobhunt answers list --search "..."` |
| reuse fewer or more similar answers | `[answers] bank_min_score` in `data/preferences.toml` | a few `answers list --search` checks |
| answer a new kind of question by rule | `answers/resolvers.py` `resolve()` | a case in `tests/test_answers_resolvers.py` |
| change your master résumé | `data/resume_source.md` (keep the shape of `samples/resume.example.md`) | `jobhunt tailor <job> --no-llm` to see it parsed |
| allow more or fewer rewrite rounds | `[tailor] max_rounds` in `data/preferences.toml` | `jobhunt tailor <job>` |
| add a rule the tailor checks | `tailor/checks.py` `_content_checks` / `check_draft` | a case in `tests/test_tailor_rules.py` |
| connect Gmail (read-only) | an OAuth client in Google Cloud, then `jobhunt gmail-login` ([gmail-setup.md](gmail-setup.md)) | `jobhunt doctor` |
| allow live submits | `[submit] enabled = true` and `[gmail] token_path` in `data/preferences.toml` | `jobhunt doctor` |
| answer an unconfirmed submit | `jobhunt sent <#> confirmed` or `not_sent` | `jobhunt attempts` |
| watch the browser fill a form | `[browser] headless = false` in `data/preferences.toml` | `jobhunt apply <job>` |
| support a new kind of form field | Greenhouse: `apply/channels/greenhouse.py` `_fill_one` + `_read_back`; other ATS: `ENUMERATE_JS`, `write()`, `read()` in `apply/channels/portal.py` | a field in the matching `tests/fixtures/*.html` and a test |
| see what a real form looks like to the reader | `portal.read_form()` on its URL (read-only) | add what you find to `tests/fixtures/portal_form.html` |
| stop using the form agent | `[form_agent] enabled = false` in `data/preferences.toml` | such forms are handed to you |
| record a job you applied to yourself | `jobhunt done <#> applied` (a hand-off) | `jobhunt attempts` |
| run everything every morning | `jobhunt schedule` (then run the printed `schtasks` line once); `[runner]` and `[caps]` in `data/preferences.toml` | `jobhunt run` by hand first; `state/run_status.json` |
| decide in a browser | `jobhunt console --open` | `[console] port` |
| read replies about your applications | `[gmail] token_path` in `data/preferences.toml` | `jobhunt track`, then `jobhunt progress` |
| ignore more kinds of mail, or follow another ATS's mail | `[tracker] ignore_subjects` / `ats_domains` in `data/preferences.toml` | `jobhunt track --no-llm` and `jobhunt mail list --all` |
| tie a mail to a job yourself | `jobhunt mail link <mail id> <job id>` | `jobhunt progress` |
| search Naukri | `[naukri] enabled`, `keywords`, `cities` in `data/preferences.toml`; your automation Chrome logged in | `jobhunt doctor`, `jobhunt discover --only site:naukri` |
| answer a Naukri question without being asked | `data/facts.toml` (e.g. `relocate_yes`, `[skills.years]`) or `jobhunt answers add "<question>" "<answer>"` | the next drawer uses it |
| change how the drawer is read | `READ_JS`, `wait_next`, `write` in `apply/channels/naukri.py` | the same widget in `tests/fixtures/naukri_job.html` and a test in `test_naukri_flow.py` |
| change the tailor's prompts | `tailor/prompts.py`, **bump `PROMPT_VERSION`** | `pytest tests/test_tailor_graph.py`, then a real `jobhunt tailor` |

## 19. Suggested reading order

1. [playground/jd_summary.py](../src/jobhunt/playground/jd_summary.py): the
   whole Graph API in 150 lines.
2. [discover/graph.py](../src/jobhunt/discover/graph.py), then
   [discover/nodes.py](../src/jobhunt/discover/nodes.py).
3. [triage/graph.py](../src/jobhunt/triage/graph.py), then
   [triage/nodes.py](../src/jobhunt/triage/nodes.py), then
   [triage/prompts.py](../src/jobhunt/triage/prompts.py) and
   [triage/verdict.py](../src/jobhunt/triage/verdict.py).
4. [apply/graph.py](../src/jobhunt/apply/graph.py), then
   [apply/nodes.py](../src/jobhunt/apply/nodes.py) and
   [apply/driver.py](../src/jobhunt/apply/driver.py).
5. [answers/graph.py](../src/jobhunt/answers/graph.py), then
   [answers/nodes.py](../src/jobhunt/answers/nodes.py),
   [answers/bank.py](../src/jobhunt/answers/bank.py) and
   [answers/resolvers.py](../src/jobhunt/answers/resolvers.py).
6. [tailor/graph.py](../src/jobhunt/tailor/graph.py), then
   [tailor/nodes.py](../src/jobhunt/tailor/nodes.py) and
   [tailor/checks.py](../src/jobhunt/tailor/checks.py).
7. [apply/channels/greenhouse.py](../src/jobhunt/apply/channels/greenhouse.py)
   with [core/browser.py](../src/jobhunt/core/browser.py) and the fixture
   [tests/fixtures/greenhouse_form.html](../tests/fixtures/greenhouse_form.html).
8. [apply/submit.py](../src/jobhunt/apply/submit.py) with
   [core/attempts.py](../src/jobhunt/core/attempts.py).
9. [apply/channels/portal.py](../src/jobhunt/apply/channels/portal.py), then
   [apply/form_agent.py](../src/jobhunt/apply/form_agent.py) and
   [tests/test_form_agent.py](../tests/test_form_agent.py).
10. [discover/sources/naukri.py](../src/jobhunt/discover/sources/naukri.py),
   then [apply/channels/naukri.py](../src/jobhunt/apply/channels/naukri.py) and
   `_apply_on_naukri` in [apply/submit.py](../src/jobhunt/apply/submit.py).
11. [tracker/graph.py](../src/jobhunt/tracker/graph.py), then
   [tracker/nodes.py](../src/jobhunt/tracker/nodes.py),
   [tracker/prompts.py](../src/jobhunt/tracker/prompts.py) and
   [tracker/rules.py](../src/jobhunt/tracker/rules.py).
12. [runner.py](../src/jobhunt/runner.py), then [web/app.py](../src/jobhunt/web/app.py)
   and [web/templates/app.html](../src/jobhunt/web/templates/app.html).
13. [evals/suites.py](../src/jobhunt/evals/suites.py), then
   [evals/harness.py](../src/jobhunt/evals/harness.py).
14. [core/context.py](../src/jobhunt/core/context.py) and
   [core/services.py](../src/jobhunt/core/services.py).
15. Any test file next to what you just read.
