---
type: overview
tags: [jobhunt/overview, jobhunt/layout]
source: git ls-files, docs/architecture.md
aliases: [Layout, Folder structure, Where things live]
---

# Repository layout

> **Code in `src/jobhunt/` (a package per graph plus `core/`), public neutral config in `config/`, fictional data in `samples/`, docs in `docs/`; your own data and every database live in gitignored `data/` and `state/`.**

## Top level

```text
jobhunt/
├── src/jobhunt/        the package (below)
├── tests/              offline suite + fakes + fixtures (local copies of real forms)
├── config/             settings.toml, models.toml — public, neutral defaults
├── samples/            fictional profile, résumé, JD, boards, facts, eval sets
├── scripts/            pii_guard.py, notify.ps1, jobhunt_daily.cmd, spikes/
├── docs/               architecture, walkthrough, learn/, decisions/, graphs/, vault/
├── data/   (ignored)   YOUR inputs: profile, résumé, facts, preferences, private values, Gmail token
├── state/  (ignored)   databases, artifacts, logs, run status, locks
├── .env    (ignored)   API keys, tracing switch (.env.example is the template)
├── pyproject.toml      dependencies, scripts, pytest/ruff config
├── uv.lock             pinned versions
├── langgraph.json      graphs served to Studio
└── .pre-commit-config.yaml   the PII guard hook
```

## `src/jobhunt/`

| Path | Contents | Notes |
|---|---|---|
| `cli.py` | every `jobhunt` command (Typer) | [[cli]], [[CLI reference]] |
| `runner.py` | the daily run | [[runner]], [[Daily run]] |
| `core/` | settings, env isolation, models, budget, DB + migrations, jobs/triage/applications/attempts/mail stores, HTTP client, browser, Gmail, tracing, PII, notify, setup | [[pkg-core]] |
| `discover/` | discover graph; `registry.py`; `sources/` (ATS boards, feeds, links, text, Naukri) | [[pkg-discover]], [[pkg-discover-sources]] |
| `triage/` | triage graph; `rules.py`, `prompts.py`, `verdict.py`, `profile.py`, `evaluation.py` | [[pkg-triage]] |
| `apply/` | application graph; `driver.py`, `form.py`, `submit.py`, `form_agent.py`, `channels/` (greenhouse, portal, naukri) | [[pkg-apply]], [[pkg-apply-channels]] |
| `answers/` | answers subgraph; `facts.py`, `questions.py`, `resolvers.py`, `bank.py`, `dates.py`, `prompts.py` | [[pkg-answers]] |
| `tailor/` | tailor subgraph; `resume.py`, `select.py`, `prompts.py`, `checks.py`, `render.py` | [[pkg-tailor]] |
| `tracker/` | tracker graph; `rules.py`, `prompts.py` (its record is `core/mail_store.py`) | [[pkg-tracker]] |
| `web/` | the console: `app.py`, `view.py`, `templates/`, `static/` | [[pkg-web]] |
| `evals/` | `harness.py`, `suites.py` | [[pkg-evals]] |
| `playground/` | `jd_summary.py`, `loop_probe.py` | [[pkg-playground]] |

Every graph package has the same three files: `state.py` (shapes), `nodes.py` (steps), `graph.py` (wiring and policies). Full index: [[Code MOC]].

## `state/` (gitignored, created by `jobhunt init`)

| Path | What | Note |
|---|---|---|
| `jobhunt.db` | the domain record | [[Domain database]] |
| `checkpoints.db` | application threads | [[Checkpoints database]] |
| `store.db` | the answer bank + vectors | [[Store database]] |
| `http_cache.db`, `llm_cache.db` | response and LLM caches | [[HTTP cache database]], [[LLM cache database]] |
| `artifacts/` | `resumes/<job>/<hash>/`, `forms/<job>/<time>/`, `submits/…`, `snapshots/<date>/` | [[Artifacts folder]] |
| `run_status.json`, `run_history.jsonl`, `logs/` | daily run record | [[Run status files]] |
| `evals/<suite>/<time>.json` | saved evaluation runs | [[Evaluation runs folder]] |
| `browser.lock`, `runner.lock` | cross-process locks | [[core-browser]], [[runner]] |

## `data/` (gitignored, templates from `samples/`)

`boards.json` ([[data-boards]]), `profile.md` ([[data-profile]]), `resume_source.md` ([[data-resume-source]]), `projects.json` ([[data-projects]]), `facts.toml` ([[data-facts]]), `preferences.toml` ([[data-preferences]]), `private_values.txt` ([[data-private-values]]), optional `models.toml`, Gmail client and token ([[data-gmail-credentials]]). See [[data-folder]].

## `docs/`

| Path | What |
|---|---|
| `architecture.md`, `walkthrough.md` | [[System architecture]], [[Code walkthrough summary]] |
| `learn/` | 18 chapters + glossary → [[Learn MOC]] |
| `decisions/` | 44 ADRs → [[Decisions MOC]] |
| `graphs/` | Mermaid diagrams written by `jobhunt diagrams` → [[Graphs MOC]] |
| `gmail-setup.md` | [[Runbook - Gmail login]] |
| `interview-prep.md` | [[Explaining the project]] |
| `vault/` | this Obsidian vault |

## `tests/` and `scripts/`

- `tests/test_*.py` (one per area), `fakes.py`, `http_fakes.py`, `browser_fakes.py`, `naukri_site.py`, `fixtures/` → [[Test suite]], [[Test fakes and fixtures]].
- `scripts/pii_guard.py` → [[Pre-commit and PII guard]]; `scripts/notify.ps1` → [[script-notify]]; `scripts/jobhunt_daily.cmd` → [[script-jobhunt-daily-cmd]]; `scripts/spikes/` → [[Spikes]].

## Related

- [[Code MOC]]
- [[Storage MOC]]
- [[System architecture]]
- [[Tech stack]]
- [[samples-folder]]
- [[data-folder]]
