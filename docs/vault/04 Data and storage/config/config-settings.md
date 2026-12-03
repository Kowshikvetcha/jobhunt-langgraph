---
type: config
tags: [jobhunt/config]
source: config/settings.toml, src/jobhunt/core/settings.py
milestone: M0
aliases: [settings.toml, config/settings.toml, AppSettings]
---

# config-settings

> **`config/settings.toml` — every tunable setting with a neutral, public default. Your own values go in `data/preferences.toml`, merged on top.**

## How it is loaded

`load_settings()` in [[core-settings]]: `config/settings.toml` + [[data-preferences]] (deep-merged: tables merge,
values replace) → validated by the pydantic model `AppSettings` ([[lib-pydantic]]). Every section below is one
`BaseModel` (e.g. `[triage.llm]` → `TriageLLM`); a missing key takes the model's default, and a bad value fails
at startup (e.g. `skip_below > qualify_at`). Same layering for models: [[config-models]]. Why: [[ADR-006-personal-data]].

`AppSettings` also carries `paths` (root from `JOBHUNT_HOME` or the repo), `tracing_enabled` (from
`JOBHUNT_TRACING` in [[env-file]]) and `models_raw`. Modules read settings through `services.settings` ([[core-services]]).

## budget

| Key | Default | Meaning |
|---|---|---|
| `daily_usd_cap` | 2.00 | hard stop for LLM spend per local day; LLM nodes stop calling after it ([[ADR-008-llm-budget]]) |

Read by [[core-services]] → `BudgetTracker` ([[core-budget]], [[table-llm_usage]]).

## caps

| Key | Default | Meaning |
|---|---|---|
| `portal_per_day` | 10 | applications the daily run prepares per day on ATS portals |
| `naukri_per_day` | 5 | same for Naukri |

Read by [[runner]] (apply step), [[cli]] (`apply` warns about the cap), [[web-app]] / [[web-view]] (dashboard).

## tracing

| Key | Default | Meaning |
|---|---|---|
| `project` | `"jobhunt"` | LangSmith project name; tracing itself is switched on by `JOBHUNT_TRACING=true` so the anonymizer always applies ([[ADR-007-tracing]]) |

Read by [[core-tracing]], [[cli]] (`doctor`).

## http

| Key | Default | Meaning |
|---|---|---|
| `timeout_seconds` | 30 | per-response timeout |
| `min_gap_seconds` | 1.0 | politeness gap between requests to one host |
| `user_agent` | `jobhunt/0.1 (personal job-search tool)` | sent with every request |
| `[http.host_gap_seconds]` | greenhouse boards API 0.5, Ashby API 0.5 | per-host overrides of the gap |

Read by `HttpClient.from_settings` in [[core-http]].

## discover

| Key | Default | Meaning |
|---|---|---|
| `feeds` | remotive, remoteok, jobicy | remote-job feeds swept every run |
| `cache_hours` | 6 | reuse a cached response this long ([[HTTP cache database]]); 0 disables the cache |
| `max_concurrency` | 16 | sources fetched at once (LangGraph `max_concurrency`) |
| `max_probe` | 25 | new boards probed per run |
| `reject_retry_days` | 30 | days before a rejected board candidate is probed again |
| `large_board_country` | `""` | SmartRecruiters boards with >300 postings: read this country only |

Read by [[discover-nodes]], [[core-http]], [[cli]], [[runner]].

## triage.gates

Deterministic gates (regex fragments are OR-ed, case-insensitive; place lists are plain words).

| Key | Default | Meaning |
|---|---|---|
| `title_include` | engineer, developer, scientist, analyst | title must match one |
| `title_exclude` | intern(ship), trainee, sales | title skipped if it matches |
| `title_leadership` | lead/principal/staff/manager/head/director | → `needs_me` |
| `max_years` | 0 | your years; postings asking more are skipped (0 = off) |
| `remote_required` | false | on-site/hybrid only inside `onsite_ok_places` |
| `home_names` / `home_places` | [] | your country names / cities; empty turns all country gates off ([[Home-country gates]]) |
| `remote_words` | remote, anywhere, worldwide, global | words meaning remote |
| `onsite_ok_places` | [] | where on-site is fine |
| `foreign_place_patterns` | [] | extra regexes marking a location foreign |
| `workmode_default` | `presume_onsite` | no work-mode statement + home city: `presume_onsite` or `escalate` |
| `staffing_patterns` / `services_policy` | [] / `allow` | staffing employers and `allow` / `skip` / `needs_me` |
| `score_base` | 3.0 | base of the keyword stack score (clamped 0..10) |
| `min_stack_score` | 0.0 | skip below this before any LLM call (0 = off) |
| `[triage.gates.weights]` | empty | `term = weight`, whole-word, presence only |
| `[triage.gates.negative_weights]` | empty | stacks you don't want lower the score |

Read by [[triage-rules]] via [[triage-nodes]]; the hash of `[triage]` is `rules_version` in [[table-triage]]. Also [[tailor-nodes]] (weights as keyword vocabulary), [[answers-resolvers]] (home-country gate config for work-authorization questions).

## triage.llm

| Key | Default | Meaning |
|---|---|---|
| `enabled` | true | run the LLM fit stage |
| `qualify_at` | 70 | fit ≥ this → qualified |
| `skip_below` | 45 | fit < this → skipped; between → judge |
| `judge_borderline` | true | judge borderline scores (role `judge`) |
| `max_jd_chars` | 6000 | JD trimmed to its requirements section |
| `max_concurrency` | 8 | parallel fit calls |
| `cache_days` | 30 | TTL in the [[LLM cache database]] |

Read by [[triage-graph]], [[triage-nodes]], [[triage-evaluation]], [[evals-harness]], [[cli]], [[runner]].

## answers

| Key | Default | Meaning |
|---|---|---|
| `bank_min_score` | 0.85 | reuse a saved answer for a different wording only at this similarity ([[Answer bank]]) |
| `llm` | true | let an LLM propose answers from your profile (never legal, salary or EEO) |

Read by [[answers-nodes]].

## tailor

| Key | Default | Meaning |
|---|---|---|
| `llm` | true | false = deterministic reorder only |
| `max_rounds` | 2 | rewrite → check rounds; failing bullets revert to your wording |
| `min_bullets_per_role` | 2 | keep at least this many per role |
| `max_bullet_words` | 45 | length check |
| `keywords` | 25 | job keywords ranked (and used for coverage) |
| `pdf` | true | write a PDF via a headless browser |
| `browser_channel` | `"chrome"` | Playwright channel for the PDF; `""` = Playwright's Chromium |

Read by [[tailor-nodes]], [[cli]].

## browser

| Key | Default | Meaning |
|---|---|---|
| `mode` | `launch` | `launch` a fresh Chrome per form, or `attach` to your automation Chrome over CDP ([[Launch vs attach]]) |
| `cdp_url` | `http://127.0.0.1:9222` | where to attach (Naukri always attaches) |
| `channel` | `"chrome"` | launch mode: installed Chrome |
| `headless` | true | launch mode, dry runs |
| `submit_headless` | false | live submits run in a visible window |
| `lock_timeout_seconds` | 120 | wait for another process to release the browser |
| `navigation_timeout_seconds` | 90 | page loads |
| `snapshot_keep_days` | 14 | failure snapshots kept ([[Artifacts folder]]) |

Read by [[core-browser]], [[apply-nodes]], [[apply-submit]], [[discover-nodes]] (Naukri), [[runner]].

## submit

| Key | Default | Meaning |
|---|---|---|
| `enabled` | **false** | master switch for live submits (outcome `submit_disabled` otherwise) |
| `max_open_blockers` | 2 | unresolved "did it go through?" attempts before submitting stops |
| `require_gmail` | true | refuse when Gmail cannot be read |
| `confirm_timeout_seconds` | 45 | wait for the thank-you page |
| `otp_timeout_seconds` | 480 | wait for an emailed security code |
| `after_code_timeout_seconds` | 60 | form finishing after the code |
| `receipt_timeout_seconds` | 120 | no thank-you page: look for the receipt mail (0 = never) |
| `otp_poll_seconds` | 8 | Gmail poll interval |
| `stale_started_minutes` | 30 | a `started` attempt older than this is closed as `not_sent` |

Read by [[apply-submit]], [[cli]], [[web-app]]. See [[ADR-030-live-submit-protocol]].

## gmail

| Key | Default | Meaning |
|---|---|---|
| `token_path` | `""` | authorized-user token file (gmail.readonly); empty = no Gmail. Relative paths are from the project root. `jobhunt gmail-login` sets it ([[data-gmail-credentials]]) |

Read by [[core-services]] (`gmail_token`), [[cli]].

## tracker

| Key | Default | Meaning |
|---|---|---|
| `lookback_days` | 30 | first run reads this far back |
| `max_messages` | 300 | per run, oldest first |
| `llm` | true | false = job mail waits as `pending` |
| `role` | `fast` | model role for sorting |
| `batch_size` | 6 | emails per LLM call (1..20) |
| `max_concurrency` | 4 | LLM calls at once |
| `excerpt_chars` | 1500 | body excerpt after masking |
| `ats_domains` | greenhouse.io, lever.co, ashbyhq.com, ... naukri.com (in code) | senders whose mail is about applications |
| `ignore_subjects` | security code, job alert, newsletter, ... (in code) | never about an application |

Read by [[tracker-nodes]], [[evals-suites]], [[cli]], [[runner]], [[web-app]].

## runner

| Key | Default | Meaning |
|---|---|---|
| `steps` | discover, triage, continue, apply, requests, track | order; leave one out to skip it |
| `mode` | `dry_run` | mode of threads it starts; live ones still need your `--submit` approval |
| `toast` | true | Windows notification ([[script-notify]]) |
| `chrome_command` | [] | command that starts the automation Chrome if it isn't running |
| `chrome_wait_seconds` | 60 | wait for it |
| `[runner.step_minutes]` | discover 45, triage 30, continue 30, apply 90, requests 30, track 15 | per-step timeout |

Read by [[runner]], [[core-services]] (browser provider). See [[ADR-039-daily-runner]].

## console

| Key | Default | Meaning |
|---|---|---|
| `port` | 8765 | `http://127.0.0.1:<port>`; always bound to 127.0.0.1 |

Read by [[cli]] (`console`). See [[ADR-040-web-console]].

## form_agent

| Key | Default | Meaning |
|---|---|---|
| `enabled` | true | false = unreadable forms go straight to you |
| `role` | `fast` | model role |
| `max_model_calls` | 8 | then it stops and hands the form to you |
| `max_tool_calls` | 20 | tool-call cap |

Read by [[apply-nodes]] (→ [[apply-form-agent]]), [[cli]]. See [[ADR-033-form-agent-constrained-reader]].

## naukri

| Key | Default | Meaning |
|---|---|---|
| `enabled` | false | off: discover never opens Naukri; Naukri jobs are handed to you |
| `keywords` / `cities` | [] | one search page per keyword × city |
| `experience` | 0 | Naukri's experience filter (0 = none) |
| `search_urls` | [] | full URLs; replace keywords × cities |
| `max_age_days` | 3 | older postings not saved |
| `pages_per_run` | 12 | search pages per run, rotated daily |
| `max_new_per_run` | 40 | postings opened for the full description |
| `page_delay_seconds` / `job_delay_seconds` | [4, 9] / [2, 4] | random human-like pauses |
| `scan_idle_seconds` / `scan_max_minutes` | 180 / 40 | scan stop conditions |
| `drawer_max_steps` / `drawer_wait_seconds` | 12 / 10 | apply drawer limits |

Read by [[discover-nodes]], [[discover-sources-naukri]], [[apply-nodes]], [[apply-submit]] (drawer limits, passed to [[apply-channels-naukri]]), [[runner]]. See [[ADR-035-naukri-scan-in-the-browser]], [[ADR-036-naukri-apply-after-approval]].

## Related

- [[core-settings]]
- [[data-preferences]]
- [[config-models]]
- [[Where to change things]]
- [[ADR-006-personal-data]]
- [[Storage MOC]]
