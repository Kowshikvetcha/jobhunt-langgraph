---
type: module
tags: [jobhunt/module, jobhunt/interface]
source: src/jobhunt/cli.py
milestone: M0
aliases: [cli.py, jobhunt.cli, jobhunt command, Typer app]
---

# cli.py

> **The `jobhunt` command line: a Typer app with two sub-apps, where every command builds services, calls a graph, the apply driver or a store, and prints the result with Rich.**

## Purpose

The interface layer for a person at a terminal. It parses options, builds the run's dependencies, invokes a graph (or the [[apply-driver]], the [[runner]], the console, the eval harness), streams progress and prints. It holds **no business logic**: the same graphs and driver functions are called by the [[runner]] and the [[web-app|web console]], so the three callers behave the same ([[ADR-039-daily-runner]]). Installed as the console script `jobhunt = "jobhunt.cli:app"` (`pyproject.toml`).

User-facing options of each command live in [[CLI reference]]; this note is about how the code is put together.

## Where it sits

- **Layer:** Interfaces (with Studio via `langgraph.json`), above the graphs and `core/` ([[System architecture]]).
- **Called by:** you (`uv run jobhunt ...`), and `scripts/jobhunt_daily.cmd` (which runs `jobhunt run`, see [[script-jobhunt-daily-cmd]]).
- **Calls:** [[core-services]] (`default_services()`), [[core-context]] (`AppContext`), [[core-http]] (`HttpClient`), [[core-tracing]] (`traced`), the graph builders in [[discover-graph]], [[triage-graph]], [[tracker-graph]], [[tailor-graph]], [[playground-jd-summary]], the [[apply-driver]], [[runner]], [[web-app]], [[evals-harness]], [[core-gmail]] (`login`), [[core-setup]], [[answers-bank]].

## Structure of the file

| Piece | What it is |
|---|---|
| UTF-8 reconfigure | `sys.stdout/stderr.reconfigure(encoding="utf-8", errors="replace")` at import: Windows consoles default to a legacy code page that cannot print "—" in job titles |
| `app` | `typer.Typer(no_args_is_help=True)`, the root app; every top-level command is `@app.command()` |
| `mail_app` | sub-app mounted as `jobhunt mail` (`list`, `link`) |
| `answers_app` | sub-app mounted as `jobhunt answers` (`list`, `add`, `delete`, `import`, `reindex`) |
| `console` | one `rich.console.Console()` for all output |
| style maps | `STATUS_STYLE`, `VERDICT_STYLE`, `STAGE_STYLE`, `RESUME_STYLE`, `BULLET_MARK`, `FORM_STYLE`, `CATEGORY_STYLE`: status word → Rich colour |
| `DIAGRAM_GRAPHS`, `DIAGRAM_XRAY` | graph name → `"module:attribute"` for `jobhunt diagrams`; `application` also gets an xray view |
| `PROVIDER_PACKAGES` | provider prefix → (LangChain package, API-key variable) for `doctor` |

Imports of graphs, FastAPI, uvicorn and the driver happen **inside** each command, so a command loads only what it uses.

## How commands reach the work

Six patterns cover every command:

```mermaid
flowchart LR
    CMD[command] --> S["default_services()"]
    S --> A["stream a graph<br/>hello · discover · triage · track"]
    S --> B["one-shot ainvoke<br/>tailor"]
    S --> C["_app_runner → apply driver<br/>apply · review · approve · reject · answer<br/>continue · sent · done · history · prune-threads"]
    S --> D["_bank_runner → Store<br/>answers list/add/delete/import/reindex"]
    S --> E["store reads only<br/>jobs · show · pending · threads · attempts<br/>boards · progress · mail · budget"]
    S --> F["delegate<br/>run → runner · console → uvicorn<br/>eval → harness · gmail-login · init · schedule · diagrams"]
```

1. **Streaming a graph** — `asyncio.run(run())`, where `run()` opens `HttpClient.from_settings` and iterates `graph.astream(inputs, context=AppContext(services=..., http=...), config={"max_concurrency": ...}, stream_mode=...)`. `discover` and `track` ask for `["updates", "custom"]` and get `(mode, chunk)` pairs; the custom items are progress lines from inside a node. Wrapped in `traced(settings, tags=[...])`.
2. **One-shot invoke** — `tailor` calls the compiled tailor subgraph with `ainvoke`, no checkpointer and no thread.
3. **`_app_runner(fn)`** — every application-thread command. Opens `driver.open_graph(services)` (checkpointer + Store) and an `HttpClient` in one `async with`, calls `fn(services, graph, http)`, and turns the expected errors (`AlreadyOpen`, `Busy`, `Finished`, `NotWaiting`, `KeyError`) into a red line and exit code 1.
4. **`_bank_runner(fn)`** — opens `driver.open_store(services)` and passes `answers.nodes.bank_namespace(services)`; the `answers` sub-app is built on it.
5. **Store reads** — plain queries on [[core-applications]], [[core-triage-store]], [[core-jobs]], [[core-attempts]], [[core-mail-store]], [[core-budget]]: no graph is opened, which is why `pending` is one query ([[ADR-019-applications-table-leases]]).
6. **Delegation** — `run` → `runner.run_daily`; `console` → `uvicorn.run(create_app(services), host="127.0.0.1")`; `eval` → `evals.harness.run_suite`; `gmail-login` → `core.gmail.login`; `init` → `core.setup.init_project`; `schedule` → `schtasks` through `subprocess`; `diagrams` → `get_graph().draw_mermaid()`.

## Commands

| Command | Function | Reaches |
|---|---|---|
| [[CLI reference#jobhunt init\|init]] | `init` | `init_project(project_root())` |
| [[CLI reference#jobhunt doctor\|doctor]] | `doctor` | a Rich table of ~20 checks (below) |
| [[CLI reference#jobhunt hello\|hello]] | `hello` | streams [[playground-jd-summary]], prints judge feedback |
| [[CLI reference#jobhunt budget\|budget]] | `budget` | `budget.by_role_today()` |
| [[CLI reference#jobhunt discover\|discover]] | `discover` | `discover.graph.build(site=site_timeout(...)).compile()`, streamed; `_print_result` per source |
| [[CLI reference#jobhunt boards\|boards]] | `boards` | `jobs.boards_overview()` |
| [[CLI reference#jobhunt jobs\|jobs]] | `jobs` | `jobs.recent_jobs` or `triage.listing(status)` |
| [[CLI reference#jobhunt show\|show]] | `show` | `triage.get(job_id)`: rules evidence, LLM fit table, judge |
| [[CLI reference#jobhunt triage\|triage]] | `triage` | `triage.graph.build(cache_days).compile(cache=SqliteCache(...))`, streamed |
| [[CLI reference#jobhunt eval\|eval]] / [[CLI reference#jobhunt eval-triage\|eval-triage]] | `eval_cmd`, `eval_triage` | `run_suite` per suite, `_print_eval`; `eval-triage` = `eval fit` |
| [[CLI reference#jobhunt tailor\|tailor]] | `tailor` | tailor graph `ainvoke`; `_print_resume` |
| [[CLI reference#jobhunt apply\|apply]] | `apply` | `driver.start` per job; `--top` uses `applications.candidates` |
| [[CLI reference#jobhunt pending\|pending]] / [[CLI reference#jobhunt threads\|threads]] | `pending`, `threads` | `applications.listing(stages=...)` |
| [[CLI reference#jobhunt review\|review]] | `review` | `driver.waiting_payload` → `_print_payload`; `--open` starts the screenshot viewer |
| [[CLI reference#jobhunt approve\|approve]] / [[CLI reference#jobhunt reject\|reject]] | `approve`, `reject` → `_decide` | `driver.decide(..., allow_submit=submit and live)` |
| [[CLI reference#jobhunt answer\|answer]] | `answer` | `driver.answer_questions` (prompts, or `--set ID=VALUE`) |
| [[CLI reference#jobhunt continue\|continue]] | `continue_cmd` | `driver.continue_(allow_submit=--submit)` |
| [[CLI reference#jobhunt sent\|sent]] / [[CLI reference#jobhunt done\|done]] | `sent`, `done` | `driver.answer_sent`, `driver.answer_handoff` |
| [[CLI reference#jobhunt attempts\|attempts]] | `attempts` | `attempts.listing()` |
| [[CLI reference#jobhunt history\|history]] / [[CLI reference#jobhunt prune-threads\|prune-threads]] | `history`, `prune_threads` | `driver.history`, `driver.state_at`, `driver.prune` |
| [[CLI reference#jobhunt track\|track]] | `track` | tracker graph streamed with `["updates", "custom"]` |
| [[CLI reference#jobhunt mail list\|mail list]] / [[CLI reference#jobhunt mail link\|mail link]] | `mail_list`, `mail_link` | `mail.listing`; `mail.matched` + `mail.advance(STAGE[category])` |
| [[CLI reference#jobhunt progress\|progress]] | `progress` | `mail.progress()` |
| [[CLI reference#jobhunt run\|run]] | `run` | `runner.run_daily(steps, toast, emit=console.print)`; exit 1 on problems |
| [[CLI reference#jobhunt console\|console]] | `console_cmd` | `uvicorn.run(create_app(services))` on 127.0.0.1 |
| [[CLI reference#jobhunt gmail-login\|gmail-login]] | `gmail_login` | `core.gmail.login`, `GmailReader.health`, `_remember_token_path` |
| [[CLI reference#jobhunt schedule\|schedule]] | `schedule` | prints, or runs, `schtasks /Create ... /IT` for `scripts/jobhunt_daily.cmd` |
| [[CLI reference#jobhunt answers list\|answers list]] · [[CLI reference#jobhunt answers add\|add]] · [[CLI reference#jobhunt answers delete\|delete]] · [[CLI reference#jobhunt answers import\|import]] · [[CLI reference#jobhunt answers reindex\|reindex]] | `answers_*` | `bank.all_items`, `bank.save`, `store.adelete`, `store.alist_namespaces` |
| [[CLI reference#jobhunt diagrams\|diagrams]] | `diagrams` | writes `docs/graphs/<name>.md` (and `application_xray.md`) |

## Helpers

| Name | Kind | What it does |
|---|---|---|
| `_status(ok)` | function | `True/False/None` → green ok / red FAIL / yellow warn |
| `_print_result(r)` | function | one discover source line: status, jobs seen/new, ms, "(new board)" |
| `_print_eval(report)` | function | eval table per case, summary metrics, prompt/models/cost, flipped cases |
| `_app_runner(fn)` | function | checkpointer + HTTP client around a driver call; expected errors → exit 1 |
| `_print_app_line(a)` | function | `#id stage waiting/outcome job_id` (+ last error) |
| `_print_resume(r)` | function | the résumé part of a packet: file, hash, checks per round, keyword coverage, bullets rewritten / kept / reverted, dropped |
| `_print_form(f)` | function | every form field as read back (wanted vs held), problems, warnings, screenshot |
| `_print_outcome(o)` | function | the reason an attempt ended, and Naukri's drawer questions with the answers given |
| `_print_payload(app, payload)` | function | renders a pause by its kind: `review`, `check_sent`, `handoff`, `questions`, or the approval packet |
| `_decide(...)` | function | the safety logic of approve/reject (below) |
| `_remember_token_path(...)` | function | sets `[gmail] token_path` in `data/preferences.toml` only if no `[gmail]` table exists; returns `kept` / `added` / `differs` |
| `_bank_runner(fn)` | function | opens the Store for the `answers` sub-app |

### `_decide`: the CLI's live-submit gate

1. Reads the pause with `driver.waiting_payload` and prints it.
2. `live` = the pause is an approval whose packet mode is `live`.
3. Approve + live **without** `--submit` → message and exit 1 (nothing changes).
4. Approve + live **with** `--submit` → "It cannot be taken back", then you type the company name (skipped by `--yes`); a mismatch cancels.
5. Otherwise a yes/no confirm (skipped by `--yes`).
6. `driver.decide(..., allow_submit=submit and live)`, then prints the line and the outcome read from `graph.aget_state`.

This is the CLI half of [[Permission in context]] and [[ADR-030-live-submit-protocol]]: only this call (and `continue --submit`) ever sets `allow_submit`.

### `doctor` checks

Python inside `.venv` on a uv-managed interpreter · `.env` loaded and inherited variables removed (names only) · each model role: package installed and key present · `sqlite-vec` loads · domain DB path · `data/boards.json` · `data/profile.md` (masked length, redaction count) · `data/facts.toml` (count of filled facts, never values) · today's LLM spend vs cap · `data/private_values.txt` · tracing on/off · form browser mode · Chrome CDP port reachable · Naukri search pages · `[submit] enabled` · Gmail health · unresolved submits · form agent · last daily run · last tracker run.

## Design decisions

- [[ADR-039-daily-runner]] — CLI, runner and console call the same graphs and driver functions.
- [[ADR-030-live-submit-protocol]] — `approve --submit` with the company typed is the only path to a live send.
- [[ADR-007-tracing]] — `traced()` wraps streamed runs; LangSmith only through the anonymizer.
- [[ADR-005-async-first]] — `asyncio.run` per command; uvicorn without reload keeps the Proactor loop.
- [[ADR-042-gmail-login]] — `gmail-login` and the append-only edit of `preferences.toml`.
- [[ADR-015-llm-cache]] — `triage` compiles with `SqliteCache`.

## Concepts used

[[Dependency injection]] · [[Runtime context]] · [[Stream modes]] · [[Custom stream]] · [[max_concurrency]] · [[CachePolicy]] · [[Threads]] · [[Time travel]] · [[Interrupts]] · [[Command resume]] · [[Permission in context]] · [[Dry run vs live]] · [[Errors as data]]

## Libraries

[[lib-typer]] · [[lib-rich]] · [[lib-langgraph]] · [[lib-uvicorn]] · [[lib-python-stdlib]] (`asyncio`, `subprocess`, `socket`, `importlib`)

## Config and data

- Reads [[config-settings]] / [[data-preferences]] through [[core-settings]]; `gmail-login` appends a `[gmail]` table to [[data-preferences]] and writes the token described in [[data-gmail-credentials]].
- `diagrams` writes `docs/graphs/*.md`; `schedule` points at [[script-jobhunt-daily-cmd]]; `run` and `doctor` read [[Run status files]].
- `triage` uses the [[LLM cache database]]; application commands open the [[Checkpoints database]] and the [[Store database]].

## Tests

- [[Test suite#test_gmail_login.py]] runs the `gmail-login` command through Typer's runner.
- The functions behind the commands are tested directly: [[Test suite#test_application.py]], [[Test suite#test_runner.py]], [[Test suite#test_evals.py]], [[Test suite#test_jd_summary.py]].

## Gotchas

- **`stream_mode="updates"`** yields `{node_name: partial_update}` after each node; with a **list** of modes each item is `(mode, chunk)` (LEARN comments in `hello`, `discover`, `track`).
- **`max_concurrency`** in `config` caps how many tasks of one super-step run at once: how many sources are fetched together.
- **The cache backend is given at compile time** (`compile(cache=SqliteCache(...))`), so a re-run never pays twice.
- **`tailor` runs the same compiled subgraph** the application calls, alone: no checkpointer, no thread, as Studio does.
- **`console` runs uvicorn with no reload and one worker**: the M0 spike showed that keeps the Proactor loop Playwright needs on Windows.
- **Editing TOML in place loses comments**; `_remember_token_path` appends a whole `[gmail]` table instead, and leaves an existing one to you.
- **`draw_mermaid_png` calls a web service**; `diagrams` uses `draw_mermaid()` (local). In the xray view inner node ids come out as `answers\3asave`; they are rewritten to `answers__save` for renderers that reject the escape.
- **Rich eats square brackets** as markup: settings names are printed as `\[gmail]` ([[Ch13-side-effects]]).
- `doctor` probes `127.0.0.1:9222` directly, not `[browser] cdp_url`.
- `apply --top` counts the portal cap against **all** applications opened today, while the [[runner]] counts per channel.
- `--yes` on `approve --submit` skips typing the company name.

## Related

- [[CLI reference]]
- [[runner]]
- [[web-app]]
- [[apply-driver]]
- [[core-services]]
- [[core-context]]
- [[Code walkthrough summary]]
- [[Where to change things]]
