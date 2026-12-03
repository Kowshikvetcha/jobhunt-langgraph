---
type: moc
tags: [jobhunt/moc, jobhunt/code]
source: src/jobhunt/
aliases: [Code map, Modules, src/jobhunt]
---

# Code MOC

> **Every Python module under `src/jobhunt/`, one note each, grouped by package.** Graph packages share one shape: `state.py` (what the graph carries), `nodes.py` (what each step does), `graph.py` (the wiring), plus plain-Python helpers the nodes call.

## How the packages depend on each other

```mermaid
flowchart TB
    subgraph callers["callers"]
        CLI[cli] --- RUN[runner]
        WEB[web] --- EV[evals]
    end
    subgraph graphs["graph packages"]
        DIS[discover] --- TRI[triage]
        APP[apply] --- ANS[answers]
        TAI[tailor] --- TRK[tracker]
    end
    CORE[core<br/>settings, models, budget, db, stores,<br/>http, browser, gmail, pii, tracing]
    PG[playground]
    callers --> graphs
    callers --> CORE
    graphs --> CORE
    APP -->|answers subgraph is a node| ANS
    APP -->|tailor node calls the subgraph| TAI
    PG --> CORE
```

A node gets what it needs through the runtime context, never through imports of global state: see [[Dependency injection]], [[core-context]], [[core-services]].

## Entry points — `03 Code/top`

| Note | File | Role |
|---|---|---|
| [[cli]] | `cli.py` | the `jobhunt` command line (Typer + Rich); every command in [[CLI reference]] |
| [[runner]] | `runner.py` | the daily run: discover → triage → continue → apply → requests → track, never submits ([[Daily run]]) |

## core — [[pkg-core]]

Shared plumbing every graph uses. No LangGraph graphs here.

| Note | Role |
|---|---|
| [[core-settings]] | public defaults in `config/` merged with personal overrides in `data/` |
| [[core-env]] | project-isolated environment variables: only the project's own `.env` |
| [[core-models]] | `ModelRegistry`: role name → chat model / embeddings, from config |
| [[core-budget]] | daily LLM budget with a hard stop; every call priced and recorded |
| [[core-context]] | `AppContext`, the runtime context every graph declares |
| [[core-services]] | the long-lived dependencies nodes need (settings, models, budget, stores, browser) |
| [[core-setup]] | `jobhunt init`: folders and starter files for a fresh clone |
| [[core-db]] | the domain database: plain sqlite3 + numbered migrations |
| [[core-jobs]] | jobs, board registry and discover runs in the domain DB |
| [[core-triage-store]] | which jobs to triage, and their verdicts |
| [[core-applications]] | the `applications` table: one row per attempt/thread, stages, leases |
| [[core-attempts]] | live submit attempts: the fail-closed, at-most-once protocol |
| [[core-mail-store]] | the tracker's record: mail seen, runs, where each job stands |
| [[core-http]] | async HTTP: per-host politeness gap, SQLite response cache, retry-aware errors |
| [[core-browser]] | the form browser: one page at a time behind a lock; launch or attach |
| [[core-gmail]] | Gmail: health check, emailed security codes, the tracker's reader |
| [[core-pii]] | private values: masking, the commit guard, the trace anonymizer |
| [[core-tracing]] | LangSmith tracing that always goes through the anonymizer |
| [[core-notify]] | a Windows toast for the daily run; never raises |

## discover — [[pkg-discover]] · [[Discover (graph)]]

| Note | Role |
|---|---|
| [[discover-state]] | input, internal and output schemas; the payload of each parallel fetch |
| [[discover-nodes]] | plan_sources → fetch_source × N → collect → probe → finish; scan_site for Naukri |
| [[discover-graph]] | the wiring, policies and error handler |
| [[discover-registry]] | which sources to fetch: boards file, feeds, new-board candidates |
| [[pkg-discover-sources]] | the source fetchers package |
| [[discover-sources-base]] | what every source returns; the two deliberate failure kinds |
| [[discover-sources-boards]] | one async fetcher per ATS's public board API |
| [[discover-sources-feeds]] | free remote-job feeds |
| [[discover-sources-links]] | recognising ATS links in text (new boards from job descriptions) |
| [[discover-sources-naukri]] | Naukri search and job pages read in your logged-in Chrome |
| [[discover-sources-text]] | HTML → plain text for job descriptions |

## triage — [[pkg-triage]] · [[Triage (graph)]]

| Note | Role |
|---|---|
| [[triage-state]] | state and the payloads of the three fan-outs |
| [[triage-nodes]] | select_jobs → fetch_jd → apply_rules → assess_fit → judge → finish |
| [[triage-graph]] | the wiring, cache policies |
| [[triage-rules]] | deterministic gates: work mode, years, keyword score, location, country, sponsorship |
| [[triage-prompts]] | the fit rubric and the judge's, with their output schemas |
| [[triage-verdict]] | from an LLM assessment to a verdict, in plain code |
| [[triage-profile]] | the minimised candidate profile the LLM reads |
| [[triage-evaluation]] | the small labelled evaluation of the LLM stage |

## apply — [[pkg-apply]] · [[Application (graph)]]

| Note | Role |
|---|---|
| [[apply-state]] | an application thread's state and the shapes of your decisions |
| [[apply-nodes]] | load_job, tailor, read_form, fill_form, prepare, approve, handoff, record… |
| [[apply-graph]] | the wiring: one thread per job attempt, paused for you |
| [[apply-driver]] | start, decide (resume), continue, inspect, prune threads, from any process |
| [[apply-form]] | approved answers → fill plan; fill report → what you approve |
| [[apply-submit]] | the submit node: the only code that can send an application |
| [[apply-form-agent]] | the read-only agent for forms code cannot read |
| [[pkg-apply-channels]] | the per-site form fillers |
| [[apply-channels-greenhouse]] | fill a Greenhouse form and prove what it holds |
| [[apply-channels-portal]] | any other ATS form, read from the page itself |
| [[apply-channels-naukri]] | Naukri's Apply button and its question drawer |

## answers — [[pkg-answers]] · [[Answers (subgraph)]]

| Note | Role |
|---|---|
| [[answers-state]] | the subgraph's own state and its input/output schemas |
| [[answers-nodes]] | collect_questions → resolve × N → ask_you (one pause) → save |
| [[answers-graph]] | the wiring |
| [[answers-questions]] | which questions a form asks (Greenhouse API, or read from the page) |
| [[answers-facts]] | the model of `data/facts.toml` |
| [[answers-resolvers]] | deterministic answers from confirmed facts; option fitting |
| [[answers-dates]] | absolute and relative dates in answers |
| [[answers-bank]] | your past answers in LangGraph's Store, searched by meaning |
| [[answers-prompts]] | LLM proposals for non-sensitive questions and the judge's check |

## tailor — [[pkg-tailor]] · [[Tailor (subgraph)]]

| Note | Role |
|---|---|
| [[tailor-state]] | the subgraph's state (mapped in and out by the calling node) |
| [[tailor-nodes]] | load_master → rewrite → check → (repair loop) → compose → render |
| [[tailor-graph]] | the wiring |
| [[tailor-resume]] | the master résumé as data: ids, masked view |
| [[tailor-select]] | the rule half: keywords, projects, stack line |
| [[tailor-prompts]] | `Draft` with citations and the `FactCheck` judge schema |
| [[tailor-checks]] | code rules first, then repair what fails |
| [[tailor-render]] | Markdown → HTML → PDF with headless Chrome |

## tracker — [[pkg-tracker]] · [[Tracker (graph)]]

| Note | Role |
|---|---|
| [[tracker-state]] | state (deliberately no mail bodies) |
| [[tracker-nodes]] | fetch_mail → screen → classify × batches → match → finish |
| [[tracker-graph]] | the wiring |
| [[tracker-rules]] | the screen, company keys, matching, stages |
| [[tracker-prompts]] | `MailBatch`, masked excerpts, checking a batch answer |

## web — [[pkg-web]] · [[Web console]]

| Note | Role |
|---|---|
| [[web-app]] | FastAPI routes, safety (Host check, form token, CSP), background resumes, SSE |
| [[web-view]] | what the pages draw, computed from store rows |
| [[web-templates]] | the Jinja2 templates |
| [[web-static]] | `console.css`, `console.js`, the favicon |

## evals — [[pkg-evals]]

| Note | Role |
|---|---|
| [[evals-suites]] | the three suites (fit, answers, mail): targets and evaluators |
| [[evals-harness]] | running a suite on LangSmith's evaluator API, results kept locally |

## playground — [[pkg-playground]]

| Note | Role |
|---|---|
| [[playground-jd-summary]] | the M0 learning graph: summarise a JD with a judge loop ([[JD summary (graph)]]) |
| [[playground-loop-probe]] | reports which asyncio event loop a node runs on ([[Loop probe (graph)]]) |

## Related

[[Home]] · [[Graphs MOC]] · [[Repository layout]] · [[Code walkthrough summary]] · [[Where to change things]] · [[Test suite]]
