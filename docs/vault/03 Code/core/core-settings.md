---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/config]
source: src/jobhunt/core/settings.py
milestone: M0
aliases: [core/settings.py, jobhunt.core.settings, AppSettings, load_settings, Paths]
---

# core/settings.py

> **Settings in two layers: neutral defaults in `config/*.toml` (in git) with your overrides from `data/*.toml` (gitignored) merged on top, validated into one pydantic `AppSettings`.**

## Purpose

One typed object that every part of the project reads its tuning from. The public repo carries only neutral defaults; everything personal (your gates, caps, Gmail token path, Chrome command) lives in `data/preferences.toml` and overrides key by key ([[ADR-006-personal-data]]). Pydantic validates ranges and cross-field rules at load time, so a bad value fails at startup instead of mid-run. It also owns `Paths`: every file location under `config/`, `data/`, `state/` and `samples/`.

## Where it sits

- **Called by:** [[core-services]] (`build_services` → `load_settings(root)`), [[cli]] (`gmail-login`, `init`), and directly by many modules for types (`BrowserSettings` in [[core-browser]], `AppSettings` in [[core-http]] and [[core-tracing]], the triage, tracker and naukri code).
- **Calls:** nothing in the project; `tomllib`, `os.environ` (`JOBHUNT_HOME`, `JOBHUNT_TRACING`).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `project_root()` | function | the repo root, or `JOBHUNT_HOME` if set (tests point it at a temp folder) |
| `deep_merge(base, override)` | function | recursive merge: tables merge, values replace |
| `load_layered_toml(public, private)` | function | reads both files if present and merges private over public |
| `BudgetSettings` | model | `[budget] daily_usd_cap` (default 2.0) |
| `CapsSettings` | model | `[caps] portal_per_day` (10), `naukri_per_day` (5) |
| `TracingSettings` | model | `[tracing] project` |
| `HttpSettings` | model | `[http]` timeout, `min_gap_seconds`, `host_gap_seconds`, honest `user_agent` |
| `DiscoverSettings` | model | `[discover]` feeds, `cache_hours`, `max_concurrency`, `max_probe`, `reject_retry_days`, `large_board_country` |
| `TriageGates` | model | `[triage.gates]`: title include/exclude/leadership regexes, years, remote and home-country gates, staffing patterns, keyword weights |
| `TriageLLM` | model | `[triage.llm]`: `qualify_at`, `skip_below` (validator: `skip_below <= qualify_at`), judge, JD length, concurrency, `cache_days` |
| `TriageSettings` | model | `gates` + `llm` |
| `AnswersSettings` | model | `[answers] bank_min_score` (0.85), `llm` |
| `TailorSettings` | model | `[tailor]` `llm`, `max_rounds`, bullets, keywords, `pdf`, `browser_channel` |
| `BrowserSettings` | model | `[browser]` `mode` (`launch` / `attach`), `cdp_url`, `channel`, `headless`, `submit_headless`, lock and navigation timeouts, `snapshot_keep_days` |
| `SubmitSettings` | model | `[submit]` `enabled` (false), `max_open_blockers`, `require_gmail`, confirmation / code / receipt timeouts, `stale_started_minutes` |
| `GmailSettings` | model | `[gmail] token_path` (empty = no Gmail) |
| `TrackerSettings` | model | `[tracker]` lookback, `max_messages`, `llm`, `role`, `batch_size`, concurrency, `excerpt_chars`, `ats_domains`, `ignore_subjects` |
| `RunnerStep` | type | `Literal["discover", "triage", "continue", "apply", "requests", "track"]` |
| `RunnerSettings` | model | `[runner]` `steps`, `mode`, `step_minutes`, `toast`, `chrome_command`, `chrome_wait_seconds` |
| `ConsoleSettings` | model | `[console] port` (8765; 1024–65535) |
| `FormAgentSettings` | model | `[form_agent]` `enabled`, `role`, `max_model_calls`, `max_tool_calls` |
| `NaukriSettings` | model | `[naukri]` search keywords × cities, freshness, pages per run, random delays (validator: `0 <= min <= max`), scan idle/max time, drawer limits |
| `Paths` | model | `root`, `config`, `data`, `state`, `samples` + properties for every file (below) |
| `AppSettings` | model | all sections above + `tracing_enabled` + `models_raw` (the merged models TOML) |
| `load_settings(root=None)` | function | builds `AppSettings` from both TOML layers and `JOBHUNT_TRACING` |

### `Paths` properties

| Property | File |
|---|---|
| `domain_db` | `state/jobhunt.db` ([[Domain database]]) |
| `checkpoints_db` · `store_db` | `state/checkpoints.db` · `state/store.db` |
| `http_cache_db` · `llm_cache_db` | `state/http_cache.db` · `state/llm_cache.db` |
| `artifacts` | `state/artifacts` ([[Artifacts folder]]) |
| `browser_lock` · `runner_lock` | `state/browser.lock` · `state/runner.lock` |
| `run_status` · `run_history` | `state/run_status.json` · `state/run_history.jsonl` ([[Run status files]]) |
| `private_values` · `boards_file` · `profile` | `data/private_values.txt` · `data/boards.json` · `data/profile.md` |
| `facts` · `resume_source` · `projects` | `data/facts.toml` · `data/resume_source.md` · `data/projects.json` |

## How it works

```mermaid
flowchart LR
    A["config/settings.toml<br/>(public defaults)"] --> M["deep_merge"]
    B["data/preferences.toml<br/>(yours, gitignored)"] --> M
    M --> P["AppSettings(**merged)<br/>pydantic validation"]
    C["config/models.toml"] --> M2["deep_merge"] --> R["models_raw"]
    D["data/models.toml"] --> M2
    E["JOBHUNT_TRACING in .env"] --> P
    R --> P
```

`load_settings` assumes the environment has already been isolated ([[core-env]] runs first in [[core-services]]), because `JOBHUNT_TRACING` is read from `os.environ`. Every section has defaults, so an empty `data/` still loads.

## Design decisions

- [[ADR-006-personal-data]] — public defaults, private overrides, `deep_merge`.
- [[ADR-004-own-environment]] — `JOBHUNT_HOME` and `JOBHUNT_*` belong to the project.
- [[ADR-017-home-country-gates]] — the `home_names` / `home_places` / `foreign_place_patterns` gates.
- [[ADR-028-browser-layer]] / [[ADR-043-forms-in-your-chrome]] — `[browser] mode` default `launch`, your setting `attach`.

## Concepts used

[[Privacy model]] · [[Home-country gates]] · [[Launch vs attach]] · [[Dry run vs live]]

## Libraries

[[lib-pydantic]] (`BaseModel`, `Field`, `model_validator`) · [[lib-python-stdlib]] (`tomllib`). `pydantic-settings` is a declared dependency ([[lib-pydantic-settings]]) but this module does not use it: it loads TOML itself.

## Config and data

[[config-settings]] (one heading per section) · [[data-preferences]] · [[config-models]] · [[env-file]] (`JOBHUNT_TRACING`, `JOBHUNT_HOME`) · [[data-folder]]

## Tests

[[Test suite#test_core.py]] (`deep_merge`, private preferences override public defaults) and every test that builds a project home through `JOBHUNT_HOME` ([[Test fakes and fixtures]]).

## Gotchas

- `Paths` points at `data/` and `state/`, which hold personal data: tests never read them, they set `JOBHUNT_HOME` to a temp folder.
- `page_delay_seconds` and `job_delay_seconds` are `[min, max]` pairs; the validator rejects `min > max`.
- A changed `[triage]` section changes the triage verdict stamp, so the next triage re-checks every job ([[Where to change things]]).
- `submit.enabled` defaults to **false**: a live approval ends as `submit_disabled` until you switch it on in your preferences.

## Related

- [[config-settings]]
- [[data-preferences]]
- [[core-services]]
- [[core-env]]
- [[core-models]]
- [[pkg-core]]
- [[Where to change things]]
