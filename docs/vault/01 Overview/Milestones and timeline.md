---
type: overview
tags: [jobhunt/overview, jobhunt/history]
source: docs/learn/00-roadmap.md, git log
aliases: [Timeline, Roadmap, History, Changelog]
---

# Milestones and timeline

> **Eleven milestones (M0–M10, with M6 in three parts) built between 2026-11-29 and 2026-12-01, then a "going live" round after the first live day.** Each milestone ends with something runnable, tests, a chapter and ADRs.

## The milestones

| # | What was built | LangGraph / LangChain concepts | Chapter(s) | ADRs |
|---|---|---|---|---|
| **M0** | setup, model roles, budget, privacy guards, the JD-summary graph with a judge loop | [[StateGraph]], [[Nodes and edges]], [[Conditional edges]], [[Runtime context]], [[Structured output]], [[LLM-as-judge]], [[Agent Server and Studio]], [[LangSmith tracing]] | [[Ch01-langgraph-mental-model]], [[Ch02-tooling]] | [[ADR-001-graph-api]]–[[ADR-009-sqlite]] |
| **M1** | [[Discover (graph)]]: boards and feeds in parallel, source health, new boards | [[Send fan-out]], [[State and reducers]], [[max_concurrency]], [[Input and output schemas]], [[RetryPolicy]], [[TimeoutPolicy]], [[Error handlers]] | [[Ch03-parallelism]], [[Ch04-reliability]] | [[ADR-010-http-client]]–[[ADR-013-board-registry]] |
| **M2** | [[Triage (graph)]]: rules first, LLM fit facts, judge on borderline | [[CachePolicy]], [[LLM budget]], [[Model roles]], [[Rules-first funnel]] | [[Ch05-llm-nodes]], [[Ch06-models-judges-cost]] | [[ADR-014-rules-first-llm-facts]]–[[ADR-017-home-country-gates]] |
| **M3** | [[Application (graph)]]: a thread per attempt, paused for review and approval | [[Checkpointer]], [[Threads]], [[Durability]], [[Time travel]], [[Interrupts]], [[Command resume]], [[Joins]], [[Leases]] | [[Ch07-checkpoints-threads]], [[Ch08-interrupts]] | [[ADR-018-thread-per-attempt]]–[[ADR-020-approval-binding]] |
| **M4** | [[Answers (subgraph)]]: the answer bank, one batched pause | [[Store]], [[Embedding index]], [[Subgraphs]], [[Batched interrupt]] | [[Ch09-store-memory]], [[Ch10-subgraphs]] | [[ADR-021-answer-bank-store]]–[[ADR-023-answers-subgraph]] |
| **M5** | [[Tailor (subgraph)]]: rewrite, rules + judge, revert, PDF | [[Evaluator-optimizer]], [[State mapping]], [[Reversible masking]] | [[Ch11-workflow-patterns]] | [[ADR-024-tailor-evaluator-optimizer]]–[[ADR-027-reversible-masking]] |
| **M6a** | Greenhouse forms filled in a dry run, read back, in the approval | [[Launch vs attach]], [[Read-back]], [[Route interception]], [[Failure snapshot]] | [[Ch12-browser-nodes]] | [[ADR-028-browser-layer]], [[ADR-029-greenhouse-dry-run-fill]] |
| **M6b** | live submit after approval, at most once | [[At most once]], [[Write-ahead record]], [[Partial unique index]], [[Permission in context]] | [[Ch13-side-effects]] | [[ADR-030-live-submit-protocol]], [[ADR-031-gmail-security-codes]] |
| **M6c** | other ATS forms read from the page, the [[Form agent]], hand-off | [[create_agent]], [[Tools and ToolRuntime]], [[ToolStrategy]], [[Agent middleware]], [[Prompt injection defence]] | [[Ch14-agents]] | [[ADR-032-portal-forms-read-from-the-page]]–[[ADR-034-handoff-to-you]] |
| **M7** | Naukri: scanned in your Chrome, applied to after your approval | [[Idle timeout and heartbeat]], [[Custom stream]] | [[Ch04-reliability]], [[Ch08-interrupts]], [[Ch12-browser-nodes]], [[Ch13-side-effects]] | [[ADR-035-naukri-scan-in-the-browser]], [[ADR-036-naukri-apply-after-approval]] |
| **M8** | [[Tracker (graph)]] over Gmail | [[Batched classification]], [[Stream modes]] | [[Ch15-classification-streaming]] | [[ADR-037-tracker-rules-batched-llm-code-match]], [[ADR-038-mail-privacy]] |
| **M9** | [[Daily run]] + [[Web console]] + Windows task | [[Resume requests queue]], [[Content Security Policy]] | [[Ch16-serving-graphs]] | [[ADR-039-daily-runner]], [[ADR-040-web-console]] |
| **M10** | evaluations + portfolio README | [[LangSmith evaluations]], [[False-answer rate]], [[Saturated eval set]] | [[Ch17-evaluating-llm-systems]] | [[ADR-041-evaluations]] |
| live | first live day fixes, own Gmail token, forms in your Chrome, console redesign | — | — | [[ADR-042-gmail-login]], [[ADR-043-forms-in-your-chrome]], [[ADR-044-console-redesign]] |

## Commit timeline

One row per commit on `main` (`git log --date=short`).

| Date | Commit | What landed | Chapter | ADRs |
|---|---|---|---|---|
| 2026-11-29 | `1f24a47` | **M0**: foundations — uv project, settings, env isolation, model roles, budget, tracing, PII guard, `jd_summary` graph, spikes | [[Ch01-langgraph-mental-model]], [[Ch02-tooling]] | 001–009 |
| 2026-11-29 | `b520bfd` | Privacy: numbers matched in any spelling; sectioned private-values template | — | [[ADR-006-personal-data]] |
| 2026-11-29 | `385fd21` | **M1**: discover graph, parallel board and feed fetching with source health | [[Ch03-parallelism]], [[Ch04-reliability]] | 010–013 |
| 2026-11-29 | `278e5b8` | **M2**: triage graph (rules first, LLM fit facts, judge on borderline) | [[Ch05-llm-nodes]], [[Ch06-models-judges-cost]] | 014–017 |
| 2026-11-29 | `8abe034` | Docs: the code walkthrough (one job through discover and triage) | [[Code walkthrough summary]] | — |
| 2026-11-29 | `f74b4b0` | **M3**: application threads that pause for review and approval | [[Ch07-checkpoints-threads]], [[Ch08-interrupts]] | 018–020 |
| 2026-11-29 | `1b6b84f` | **M4**: screening-answer bank (answers subgraph, Store, one batched pause) | [[Ch09-store-memory]], [[Ch10-subgraphs]] | 021–023 |
| 2026-11-30 | `7c2ec9d` | **M5**: résumé tailoring (evaluator-optimizer loop, PDF) | [[Ch11-workflow-patterns]] | 024–027 |
| 2026-11-30 | `08bfad7` | **M6a**: Greenhouse forms filled in a dry run, read back, shown in the approval | [[Ch12-browser-nodes]] | 028–029 |
| 2026-11-30 | `1295ee0` | **M6b**: live submit after approval, at most once | [[Ch13-side-effects]] | 030–031 |
| 2026-11-30 | `37adcef` | **M6c**: other ATS forms read from the page, a read-only form agent, hand-off | [[Ch14-agents]] | 032–034 |
| 2026-11-30 | `811153b` | **M7**: Naukri searched in your browser, applied to after your approval | [[Ch04-reliability]], [[Ch13-side-effects]] | 035–036 |
| 2026-11-30 | `8d15857` | **M8**: Gmail tracker — rules screen, checked batch sorting, code matching | [[Ch15-classification-streaming]] | 037–038 |
| 2026-11-30 | `ccc055e` | **M9**: daily run and a local web console | [[Ch16-serving-graphs]] | 039–040 |
| 2026-12-01 | `aef99da` | **M10**: evaluations on LangSmith's evaluator API, portfolio README | [[Ch17-evaluating-llm-systems]] | [[ADR-041-evaluations]] |
| 2026-12-01 | `3374c94` | `gmail-login`: jobhunt's own read-only Gmail token | [[Runbook - Gmail login]] | [[ADR-042-gmail-login]] |
| 2026-12-01 | `c57e851` | answers: lakh-per-annum options, "Other" for plain facts, legal name, minimum salary | — | [[ADR-022-facts-and-sensitive-answers]] |
| 2026-12-01 | `4e08a1a` | console: "Working…" from the click; stop the Store's batch task | — | [[ADR-040-web-console]] |
| 2026-12-01 | `d289d3a` | dates in answers, Workable fields, a second try for Greenhouse dropdowns | — | [[ADR-029-greenhouse-dry-run-fill]], [[ADR-032-portal-forms-read-from-the-page]] |
| 2026-12-01 | `b125fb6` | security code named only in the subject; race select behind the Hispanic/Latino question | — | [[ADR-031-gmail-security-codes]] |
| 2026-12-01 | `2d93e17` | submit: confirmed by the company's thank-you mail; longer waits for slow pages | [[Ch13-side-effects]] | [[ADR-030-live-submit-protocol]] |
| 2026-12-01 | `1e2b1bc` | forms in your automation Chrome, started on demand | [[Ch12-browser-nodes]] | [[ADR-043-forms-in-your-chrome]] |
| 2026-12-01 | `2197ed1` | docs: interview prep and README after the first live day | [[Explaining the project]] | — |
| 2026-12-01 | `d3098a1` | console: applied-vs-not dashboard, new look, explanations, Apply buttons | [[Ch16-serving-graphs]] | [[ADR-044-console-redesign]] |
| 2026-12-01 | `247743d` | console: `Referrer-Policy: same-origin`, so browser form posts are accepted | — | [[ADR-044-console-redesign]] |
| 2026-12-01 | `93a56e2` | docs: interview prep for the console redesign | [[Explaining the project]] | — |
| 2026-12-02 | `c977a48` | Ashby: résumé field, required questions, relocation, form errors, success page | — | [[ADR-032-portal-forms-read-from-the-page]] |

## Graph versions

Paused threads can outlive code changes, so the application graph stamps `GRAPH_VERSION` on every checkpoint and row: v2 answers (M4), v3 tailor (M5), v4 fill_form (M6a), v5 live submit (M6b), v6 read_form + form agent + handoff (M6c), **v7** Naukri + `answers_again` (M7, current). See [[apply-graph]].

## What is still a next step (as of the first live day)

From the interview notes' "built vs planned": Naukri's first live Apply, installing the Windows task, and uploads to LangSmith (needs a key) had not happened yet; describe those as next steps, not as done.

## Related

- [[Learn MOC]]
- [[Decisions MOC]]
- [[Ch00-roadmap]]
- [[By the numbers]]
- [[Explaining the project]]
- [[What jobhunt is]]
- [[Graphs MOC]]
