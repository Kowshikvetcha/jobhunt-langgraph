---
type: operations
tags: [jobhunt/operations, jobhunt/cli]
source: src/jobhunt/cli.py
milestone: M0–M10
aliases: [CLI, Commands, jobhunt commands]
---

# CLI reference

> **Every `jobhunt` command (Typer, `src/jobhunt/cli.py`): what it does, its options, an example, what it calls and when it was added.** Run with `uv run jobhunt <cmd>` or the `.venv` script.

## jobhunt init

Creates `data/`, `state/`, `.env` and starter data files (private values, boards, profile, facts, résumé source, projects) from `samples/`. Never overwrites. Not `preferences.toml`.
- Options: none. Example: `jobhunt init`
- Calls: [[core-setup]], [[data-folder]]. Milestone: M0.

## jobhunt doctor

Checks the environment and reports each item: Python, `.env`, models, sqlite-vec, boards, profile, facts, budget, private values, tracing, browser, CDP on :9222, Naukri, live submit, Gmail, unresolved submits, form agent, daily run, tracker.
- Options: none. Example: `jobhunt doctor`
- Calls: [[core-setup]], [[core-settings]]. Milestone: M0 (grown since).

## jobhunt hello

Runs the learning graph on a job description.
- Options: `--jd PATH` (default: a sample). Example: `jobhunt hello --jd samples/jd.txt`
- Calls: [[JD summary (graph)]]. Milestone: M0.

## jobhunt budget

Shows today's LLM spend against `[budget] daily_usd_cap` (2.00) by role.
- Options: none. Example: `jobhunt budget`
- Calls: [[core-budget]], [[table-llm_usage]]. Milestone: M0.

## jobhunt discover

Fetches all boards and feeds (and Naukri if enabled), probes new boards.
- Options: `--only ID` (repeatable), `--feeds/--no-feeds`, `--sites/--no-sites`, `--discovery/--no-discovery`, `--fresh` (bypass the HTTP cache).
- Example: `jobhunt discover --only greenhouse:acme --no-discovery`
- Calls: [[Discover (graph)]]. Milestone: M1 (sites M7).

## jobhunt boards

Lists the board registry with health (last status, fail streak, jobs).
- Options: none. Example: `jobhunt boards`
- Calls: [[discover-registry]], [[table-boards]]. Milestone: M1.

## jobhunt jobs

Lists jobs.
- Options: `--limit 20`, `--new`, `--status qualified|needs_me|skipped|pending`. Example: `jobhunt jobs --status qualified`
- Calls: [[core-jobs]]. Milestone: M1.

## jobhunt show

Shows one job and explains its triage verdict (gates, facts, score, judge).
- Arguments: `JOB_ID`. Example: `jobhunt show 1234`
- Calls: [[core-triage-store]], [[triage-verdict]]. Milestone: M2.

## jobhunt triage

Runs the triage funnel on new and stale jobs.
- Options: `--limit 0` (all), `--llm/--no-llm`, `--retriage`, `--job ID` (repeatable). Example: `jobhunt triage --no-llm`
- Calls: [[Triage (graph)]]. Milestone: M2.

## jobhunt eval

Runs labelled evaluation suites.
- Arguments: `[SUITES...]` from `fit`, `answers`, `mail` (default all). Options: `--langsmith`, `--batch`, `--repeat N`.
- Example: `jobhunt eval fit --repeat 3`
- Calls: [[evals-harness]], [[evals-suites]]. Milestone: M10.

## jobhunt eval-triage

Older name for `jobhunt eval fit`; same options.
- Example: `jobhunt eval-triage`
- Calls: [[triage-evaluation]]. Milestone: M2.

## jobhunt tailor

Tailors the résumé for one job outside an application.
- Arguments: `JOB_ID`. Options: `--no-llm`, `--no-pdf`. Example: `jobhunt tailor 1234 --no-pdf`
- Calls: [[Tailor (subgraph)]]. Milestone: M5.

## jobhunt apply

Starts application threads.
- Arguments: `[JOB_IDS...]`. Options: `--top N` (best qualified, limited by the portal cap minus today's opened), `--live` (thread may submit after approval).
- Example: `jobhunt apply --top 3`
- Calls: [[Application (graph)]] via [[apply-driver]]. Milestone: M3 (`--live` M6b).

## jobhunt pending

Lists applications waiting for you and what each needs (review, questions, approve, handoff, check sent).
- Options: none. Example: `jobhunt pending`
- Calls: [[core-applications]]. Milestone: M3.

## jobhunt review

Shows an application's packet: answers, résumé, read-back, blockers.
- Arguments: `APP_ID`. Options: `--open` (open the filled form in Chrome). Example: `jobhunt review 7 --open`
- Calls: [[apply-driver]]. Milestone: M3 (`--open` M6b).

## jobhunt answer

Answers open screening questions (resumes the `questions` interrupt).
- Arguments: `APP_ID`. Options: `--set ID=ANSWER` (repeatable; option numbers accepted). Example: `jobhunt answer 7 --set q3=2`
- Calls: [[Answers (subgraph)]]. Milestone: M4.

## jobhunt approve

Approves the current packet (bound to its hash).
- Arguments: `APP_ID`. Options: `--note`, `--yes/-y`, `--submit` (live: you type the company name to confirm).
- Example: `jobhunt approve 7 --submit`
- Calls: [[Application (graph)]]. Milestone: M3 (`--submit` M6b). See [[Runbook - live submit]].

## jobhunt reject

Rejects the application; the thread records it and ends.
- Arguments: `APP_ID`. Options: `--note`, `--yes`. Example: `jobhunt reject 7 --note "relocation"`
- Calls: [[Application (graph)]]. Milestone: M3.

## jobhunt continue

Resumes a thread that stopped (crash, timeout, lease expired).
- Arguments: `APP_ID`. Options: `--submit` (give submit permission to this run). Example: `jobhunt continue 7`
- Calls: [[apply-driver]]. Milestone: M3.

## jobhunt sent

Answers an unconfirmed submit: did it go through?
- Arguments: `APP_ID confirmed|not_sent`. Options: `--note`. Example: `jobhunt sent 7 confirmed`
- Calls: [[apply-submit]], [[table-attempts]]. Milestone: M6b.

## jobhunt done

Answers a handoff: you applied by hand or skipped.
- Arguments: `APP_ID applied|skipped`. Options: `--note`. Example: `jobhunt done 7 applied`
- Calls: [[Hand-off]]. Milestone: M6c.

## jobhunt attempts

Lists submit attempts and their states.
- Options: `--limit 20`. Example: `jobhunt attempts`
- Calls: [[core-attempts]]. Milestone: M6b.

## jobhunt threads

Lists application threads with their pause point.
- Options: `--all` (include finished). Example: `jobhunt threads --all`
- Calls: [[Checkpoints database]]. Milestone: M3.

## jobhunt history

Shows a thread's checkpoints, or the state at one.
- Arguments: `APP_ID`. Options: `--at CHECKPOINT`. Example: `jobhunt history 7`
- Calls: [[Time travel]]. Milestone: M3.

## jobhunt prune-threads

Deletes checkpoints of finished threads older than N days.
- Options: `--days 30`. Example: `jobhunt prune-threads --days 60`
- Calls: [[apply-driver]]. Milestone: M3.

## jobhunt track

Runs the mail tracker (needs `[gmail] token_path`).
- Options: `--days`, `--limit`, `--llm/--no-llm`. Example: `jobhunt track --days 7`
- Calls: [[Tracker (graph)]]. Milestone: M8.

## jobhunt mail list

Lists tracked mail.
- Options: `--unmatched`, `--category`, `--all`, `--limit 30`. Example: `jobhunt mail list --unmatched`
- Calls: [[core-mail-store]]. Milestone: M8.

## jobhunt mail link

Links a mail to a job by hand (and updates its progress).
- Arguments: `MAIL_ID JOB_ID`. Example: `jobhunt mail link 42 1234`
- Calls: [[core-mail-store]]. Milestone: M8.

## jobhunt progress

Shows applications with their latest stage.
- Options: `--limit 50`. Example: `jobhunt progress`
- Calls: [[table-job_progress]]. Milestone: M8.

## jobhunt run

The daily run.
- Options: `--step NAME` (repeatable: discover, triage, continue, apply, requests, track), `--toast/--no-toast`. Example: `jobhunt run --step discover --step triage`
- Calls: [[Daily run]]. Milestone: M9.

## jobhunt console

Starts the local web console (uvicorn on 127.0.0.1, no reload).
- Options: `--port` (default `[console] port`, 8765), `--open`. Example: `jobhunt console --open`
- Calls: [[Web console]]. Milestone: M9.

## jobhunt gmail-login

Runs the Google OAuth flow and saves a read-only token; sets `[gmail] token_path`.
- Options: `--client` (default `data/gmail_client.json`), `--token` (default `data/gmail_token.json`), `--browser/--no-browser`.
- Example: `jobhunt gmail-login --no-browser`
- Calls: [[core-gmail]], [[data-gmail-credentials]]. Milestone: after M10 ([[ADR-042-gmail-login]]).

## jobhunt schedule

Prints (or installs/removes) the Windows Task Scheduler entry for the daily run.
- Options: `--at 09:30`, `--name jobhunt-daily`, `--install`, `--remove`. Example: `jobhunt schedule --at 08:45 --install`
- Calls: `schtasks` with `scripts\jobhunt_daily.cmd` ([[script-jobhunt-daily-cmd]]). Milestone: M9.

## jobhunt answers list

Lists the answer bank.
- Options: `--search TEXT` (semantic), `--limit 50`. Example: `jobhunt answers list --search "notice"`
- Calls: [[answers-bank]]. Milestone: M4.

## jobhunt answers add

Adds or replaces a saved answer.
- Arguments: `QUESTION TEXT`. Example: `jobhunt answers add "Do you need sponsorship?" "No"`
- Calls: [[answers-bank]]. Milestone: M4.

## jobhunt answers delete

Deletes a saved answer.
- Arguments: `KEY`. Example: `jobhunt answers delete 3f9c…`
- Calls: [[answers-bank]]. Milestone: M4.

## jobhunt answers import

Imports answers from a JSON object `{question: answer}`; keys starting with `_` are skipped.
- Arguments: `PATH`. Example: `jobhunt answers import samples/answers.example.json`
- Calls: [[answers-bank]]. Milestone: M4.

## jobhunt answers reindex

Re-embeds every saved question (after changing the embedding model or index fields).
- Example: `jobhunt answers reindex`
- Calls: [[Embedding index]]. Milestone: M4.

## jobhunt diagrams

Writes Mermaid diagrams of the graphs (plus `application_xray`) to `docs/graphs/`.
- Example: `jobhunt diagrams`
- Calls: each graph's `build()`. Milestone: M0.

## Related

- [[Operations MOC]]
- [[cli]]
- [[lib-typer]]
- [[Graphs MOC]]
- [[Runbook - first-time setup]]
- [[Where to change things]]
