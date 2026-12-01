# Architecture

All ten milestones are built (M0–M10). Decisions behind the design:
[docs/decisions](decisions/README.md); the code, function by function:
[walkthrough](walkthrough.md).

## System overview

```mermaid
flowchart TB
    subgraph callers["callers (plain Python)"]
        RUN["daily run<br/>runner.py · Windows task"]
        CLI["CLI<br/>cli.py"]
        WEB["web console<br/>web/app.py · 127.0.0.1"]
        EVAL["evaluations<br/>evals/ · LangSmith aevaluate"]
    end
    subgraph graphs["LangGraph graphs"]
        DISC["discover<br/>Send x ~115 sources + Naukri scan"]
        TRI["triage<br/>rules → LLM facts → verdict → judge"]
        APP["application (one thread per job)<br/>load → tailor ∥ read_form → answers<br/>→ fill_form → approve ⏸ → submit"]
        TRK["tracker<br/>Gmail → screen → sort (batches) → match"]
    end
    subgraph store["state/ (SQLite, gitignored)"]
        DOM[("jobhunt.db<br/>jobs, triage, applications,<br/>attempts, mail, progress")]
        CK[("checkpoints.db<br/>application threads")]
        ST[("store.db<br/>answer bank + vectors")]
        ART[/"artifacts/<br/>résumés, screenshots"/]
    end
    EXT["outside: ATS boards & forms, Naukri,<br/>Gmail (read-only), OpenAI"]
    RUN --> DISC & TRI & APP & TRK
    CLI --> DISC & TRI & APP & TRK
    WEB --> APP & TRK
    EVAL -. "same code paths,<br/>fictional cases" .-> TRI & APP & TRK
    DISC & TRI & APP & TRK --> DOM
    APP --> CK & ST & ART
    graphs <--> EXT
```

The graphs never call each other: they share the domain database. Each
application is its own top-level thread, so a pause waits on disk for days;
the callers decide when a graph runs, and only a call you make carries
permission to submit (ADR-030, ADR-039).

## Graphs

| Graph | Thread | Purpose | Status |
|---|---|---|---|
| `jd_summary` (playground) | none | Learning graph: summarize a JD, judge loop | ✅ M0 |
| `discover` | none (one-shot run) | Fan out over ATS boards and feeds (`Send`), persist postings in the map step, record per-source health, probe new boards found in job descriptions; **Naukri** read in your logged-in Chrome by its own node (`scan_site`: idle timeout + heartbeats, progress on the custom stream) | ✅ M1, Naukri M7 |
| `triage` | none (one-shot run) | Title gate → rule gates → LLM fit facts (cached) → code verdict → judge on borderline (cached); verdicts in `triage` | ✅ M2 |
| `application` | **one per job attempt** (`job:<id>:<n>`), checkpointed (`durability="sync"`) | load → (review pause) → tailor ∥ (**read_form** → answers) → **fill_form** (browser: fill + read back) → prepare → **approve pause** → **submit** (live only with `approve --submit`: gates, refill must match, write-ahead click, code from Gmail) → (check_sent pause) → record; or prepare → **handoff pause** (you apply by hand) → record. **Naukri**: read_form reads the job page; your approval comes before the Apply click; the drawer is answered only from approved answers, rules and the bank; a new question → **answers_again** (the same subgraph) → approve again | ✅ M3, answers M4, tailor M5, fill M6a, submit M6b, other ATS + hand-off M6c, Naukri M7 |
| `tailor` (subgraph) | **called** from the application's `tailor` node (state mapped in and out; parent's checkpointer) | rules pick keywords, projects, stack line → `smart` rewrite with citations → code rules, then `judge` → loop ≤ `max_rounds` → failing items revert → Markdown/HTML/diff + PDF (headless Chrome) | ✅ M5 |
| `answers` (subgraph) | in application (parent's checkpointer and store) | read the form → per question (`Send`): rules over `data/facts.toml` → answer bank (Store) → `fast` proposal + `judge` check → **one pause** for what is left → your answers saved to the bank | ✅ M4 |
| `form_agent` | `create_agent` inside the `read_form` node, stateless (`checkpointer=False`) | reads a form code cannot: read-only tools (list fields, text near a field, reveal the form), answers with field keys and snippet ids only, every claim checked; never fills or submits | ✅ M6c |
| `tracker` | none (one-shot run) | Gmail since the last run → rules screen (sender, subject, snippet; ignored mail never downloaded) → `classify` per batch (`Send`; one structured LLM call per batch; every answer checked, re-asked alone) → code matches mail to your application → job progress (forward only) | ✅ M8 |

The **daily run** (`jobhunt run`, `runner.py`, ✅ M9) is plain Python that
invokes these graphs with their own thread ids: discover → triage → continue
(stopped applications) → apply (new threads within `[caps]` per channel) →
requests (decisions queued in the console) → tracker; a time limit and a record
per step, `state/run_status.json`, a Windows toast, never a submit. Per-job
threads must be top-level, because an interrupt inside a subgraph pauses the
whole parent thread. The **web console** (`jobhunt console`, `web/app.py`, ✅ M9)
answers every pause through the same driver functions as the CLI (ADR-039/040).

## Layers

```mermaid
flowchart TB
    subgraph Interfaces
        CLI[CLI - Typer]
        WEB[Web console - FastAPI + Jinja2, 127.0.0.1 - M9]
        RUN[Daily run - runner.py, Windows task - M9]
        STUDIO[LangGraph Studio - langgraph dev]
    end
    subgraph Graphs
        G[discover / triage / application / tracker]
    end
    subgraph Core["core/"]
        CTX[AppContext + Services]
        MOD[ModelRegistry - roles]
        BUD[BudgetTracker]
        JOB[JobsRepo - M1]
        HTTP[HttpClient - throttle + cache - M1]
        ENV[env isolation]
        TRC[tracing + anonymizer]
        PII[pii]
    end
    subgraph Storage["state/ (SQLite)"]
        DOM[(jobhunt.db - domain)]
        HC[(http_cache.db - M1)]
        LC[(llm_cache.db - M2)]
        CK[(checkpoints.db - M3 application threads)]
        AT[(jobhunt.db attempts - M6b: write-ahead submits)]
        ST[(store.db - M4 answer bank, vector index)]
        ART[/artifacts/ - résumés M5, form screenshots and snapshots M6a/]
    end
    PDF[headless Chrome - M5 PDFs]
    BRW[form browser - M6a: launch Chrome, or attach over CDP; browser.lock. Naukri always attaches - M7]
    CLI --> G
    WEB --> G
    RUN --> G
    STUDIO --> G
    G --> CTX
    CTX --> MOD & BUD & JOB & HTTP
    BUD --> DOM
    JOB --> DOM
    HTTP --> HC
    G --> CK
    G --> ST
    G --> LC
    G --> ART
    G --> PDF
    G --> BRW
```

## Domain tables (state/jobhunt.db)

| Table | Holds | Since |
|---|---|---|
| `llm_usage` | every LLM call's tokens and cost (daily budget) | M0 |
| `jobs` | one row per posting: source, company, title, location, URL, ATS ids, first/last seen | M1 |
| `job_texts` | the job description text, apart from `jobs` (ADR-011) | M1 |
| `boards` | curated + discovered ATS boards, status, last result, failure streak (ADR-013) | M1 |
| `discover_runs` | one row per discover run, with its summary | M1 |
| `source_runs` | per-source health: one row per source per run (ADR-012) | M1 |
| `triage` | one row per job: verdict, reason, rule evidence, fit score, LLM assessment, judge (ADR-014) | M2 |
| `triage_runs` | one row per triage run, with its summary | M2 |
| `applications` | one row per application attempt (= thread): stage, what it waits for, outcome, your note, lease (ADR-019) | M3 |
| `attempts` | one row per live submit try: started → submit_clicked → confirmed / submit_unconfirmed / not_sent; a hand-applied job is a confirmed row; a Naukri drawer closed before its Save is `withdrawn` (not_sent, with the page's evidence) (ADR-030, 034, 036) | M6b |
| `otp_codes` | security codes already used (never reused) | M6b |
| `mail` | one row per Gmail message the tracker saw: ignored / pending / classified / unclassified, category, company, role, a short quote, the job it is about (no bodies) (ADR-037/038) | M8 |
| `mail_runs` | one row per tracker run, with where the next run starts | M8 |
| `job_progress` | where each job you applied to stands, from its mail (forward only; a rejection ends it) | M8 |
| `resume_requests` | decisions made in the console while the daily run held that thread's lease; the run applies them (never a live approval) (ADR-040) | M9 |

## Where things live

| Path | Contents |
|---|---|
| `config/` | Public, neutral settings and model roles |
| `data/` (gitignored) | Personal profile, master résumé (`resume_source.md`), projects (`projects.json`), preferences, facts (`facts.toml`), private values |
| `samples/` | Synthetic data for tests, demos, Studio; the evaluation sets (`triage_eval.jsonl`, `evals/answers.jsonl`, `evals/mail.jsonl`) |
| `state/` (gitignored) | SQLite databases, `browser.lock`, generated artifacts (`artifacts/resumes/<job>/<hash>/`, `artifacts/forms/<job>/<time>/form.png`, `artifacts/snapshots/<date>/`) |
| `src/jobhunt/core/` | settings, env isolation, models, budget, DB, jobs repo, HTTP client, tracing, PII, `browser.py` (form browser, lock, snapshots), `attempts.py` (live submit attempts), `gmail.py` (Gmail health, security codes) |
| `src/jobhunt/discover/` | discover graph: `state.py`, `nodes.py`, `graph.py`, `registry.py`, `sources/` (ATS fetchers, feeds, link extraction, `naukri.py`: search pages and job pages in your browser) |
| `src/jobhunt/triage/` | triage graph: `rules.py` (ported gates), `prompts.py`, `verdict.py`, `profile.py`, `evaluation.py`, `state.py`, `nodes.py`, `graph.py` |
| `src/jobhunt/apply/` | application graph: `state.py` (incl. `Decision`), `nodes.py`, `graph.py`, `driver.py` (start/decide/answer/continue/history/prune; opens the checkpointer and the Store), `form.py` (answers → fill plan, packet view), `channels/greenhouse.py` (fill + read back, submit button, confirmation, codes), `channels/portal.py` (other ATS, M6c), `channels/naukri.py` (Apply and the question drawer, M7), `form_agent.py`, `submit.py` (the submit node, Naukri's drawer protocol, `check_sent`) |
| `src/jobhunt/answers/` | answers subgraph: `facts.py` (`data/facts.toml` model), `questions.py` (reading forms), `resolvers.py` (rules, option fitting), `bank.py` (the Store), `prompts.py`, `state.py`, `nodes.py`, `graph.py` |
| `src/jobhunt/tracker/` | tracker graph: `rules.py` (screen, company keys, match, stages), `prompts.py` (`MailBatch`, masked excerpts, the batch check), `state.py`, `nodes.py`, `graph.py`; its record in `core/mail_store.py` |
| `src/jobhunt/tailor/` | tailor subgraph: `resume.py` (master résumé, ids, masked view), `select.py` (ported rules), `prompts.py` (`Draft` with citations, `FactCheck`), `checks.py` (rules, repair), `render.py` (HTML, PDF), `state.py`, `nodes.py`, `graph.py` |
| `src/jobhunt/runner.py` | the daily run: its steps, the status file, the toast (`core/notify.py`) |
| `src/jobhunt/evals/` | the evaluation suites (`suites.py`: targets, evaluators) and the harness (`harness.py`: LangSmith `aevaluate`, local or uploaded, saved runs in `state/evals/`) |
| `src/jobhunt/web/` | the web console: `app.py` (routes, safety, background resumes, SSE), `templates/` |
| `src/jobhunt/playground/` | learning graphs (`jd_summary`, `loop_probe`) |
| `scripts/` | `pii_guard.py` (pre-commit), `spikes/` (Windows checks, LangGraph behaviour spikes) |
| `docs/learn/` | concept chapters; `docs/decisions/` ADRs; `docs/graphs/` generated diagrams |
