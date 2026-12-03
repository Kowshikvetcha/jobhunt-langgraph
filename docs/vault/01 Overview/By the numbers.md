---
type: overview
tags: [jobhunt/overview, jobhunt/metrics]
source: README.md, docs/interview-prep.md
aliases: [Numbers, Metrics, Measurements]
---

# By the numbers

> **Measured figures from real runs, each with what it shows and where it comes from.** Use them when explaining the project; every one can be traced to code or a story.

## Discover and triage

| Number | What it is | Explained in |
|---|---|---|
| **~115 sources** | one sweep: 111 ATS boards, 3 remote feeds, 1 board found automatically | [[Discover (graph)]], [[Board registry]] |
| **19,383** | postings saved per sweep | [[table-jobs]] |
| **52 s → 37 s** | a full network sweep, after profiling and fixing database writes | story 2 in [[Explaining the project]] |
| **46 s → 12 s** | a re-run on the same day (cached responses) | [[HTTP cache database]] |
| **243 → 25 MB** | HTTP cache after compressing responses | [[core-http]] |
| **19,383 → 1,455 → 36** | postings → past the title rules → past every rule, to the LLM | [[Rules-first funnel]] |
| **22 + 18** | qualified jobs, plus jobs flagged for a human (`needs_me`) | [[Triage (graph)]] |
| **$0.25** | a full triage run; the judge is $0.22 of it | [[LLM budget]] |
| **20 s · $0** | re-checking all 19,383 jobs with every LLM answer from the cache | [[CachePolicy]] |
| **8 / 8** | labelled fit cases correct, after 4 prompt versions | [[Prompt version]] |

### The triage funnel

| Jobs | Stage |
|---:|---|
| 19,383 | postings considered |
| 1,455 | pass the title rules (regex on titles only) |
| 36 | pass location, work mode, years and keyword rules → LLM fit |
| 22 | borderline scores → the judge |
| 22 + 18 | qualified, plus jobs for a human to decide |

## Applications

| Number | What it is | Explained in |
|---|---|---|
| **3 runs** | a paused node runs three times for one decision: first pause, invalid answer, valid answer | [[Interrupts]] |
| **26 → 19 + 7** | a real form: questions answered from facts and rules, the rest asked in one pause (none guessed) | [[Answers (subgraph)]] |
| **0.85** | similarity needed to reuse a saved answer for a reworded question (real paraphrases scored 0.68–0.79) | [[Answer bank]] |
| **0.488 → 0.913** | a reworded question's score before and after fixing a silently ignored setting | story 4 in [[Explaining the project]] |
| **1 round · $0.0146** | tailoring a real résumé: one rewrite, rules passed, judge supported every item; one-page PDF | [[Tailor (subgraph)]] |
| **15 / 15** | fields read back as approved on a live Greenhouse form (13 / 15 before two fixes) | [[Read-back]] |
| **1 of 13** | questions on that live form that had to be asked | [[Facts file]] |
| **3 acts** | before anything is sent: `apply --live`, `[submit] enabled`, `approve --submit` with the company typed | [[Safety model]] |
| **4 / 4** | real ATS forms read by code alone (one bot check handed over) | [[Form agent]] |
| **0** | model calls to read those forms | [[ADR-032-portal-forms-read-from-the-page]] |
| **9 / 9** | Naukri drawers closed before their Save that still offer "Apply" (closing sends nothing) | [[ADR-036-naukri-apply-after-approval]] |
| **3 / 23 → 7 / 10** | Naukri postings qualified when judged on card snippets vs full descriptions | [[ADR-035-naukri-scan-in-the-browser]] |
| **20 + 3** | real Naukri job pages read: Apply, or "Apply on company site" (handed over) | [[apply-channels-naukri]] |
| **6 / 6** | live applications on the first live day (5 Greenhouse, 1 Workable), each after approval, all confirmed | [[Runbook - live submit]] |
| **4 of 5** | Greenhouse security codes read from Gmail and typed in by jobhunt | [[Security codes]] |
| **20 → 10** | attempts vs jobs on the first live day: why the dashboard counts by job | [[ADR-044-console-redesign]] |

## Tracker, evaluations, console, tests

| Number | What it is | Explained in |
|---|---|---|
| **119 → 63 + 56** | first tracker run on a real inbox: fetched → dropped by rules without downloading bodies + sorted by the LLM | [[Tracker (graph)]] |
| **4** | thank-you mails later tied to their applications, by code | [[Job progress stages]] |
| **100 %** | latest eval run: fit 8/8, answers 12/12 (0 false answers), mail 14/14 (also 42/42 with 14 emails per call, three times), ~$0.02 | [[Runbook - evaluations]], [[Saturated eval set]] |
| **0** | inline scripts, styles or event handlers in the console's pages (CSP-enforced, tested) | [[Content Security Policy]] |
| **444 + 5** | offline tests (real headless Chrome against local copies of forms, fake models) + live tests | [[Test suite]], [[Live tests]] |

## Reading them honestly

- The evaluation sets are small and fictional and scored 100 % on the first run: they guard against regressions but are too easy to compare models ([[Saturated eval set]]).
- Many figures are from single real runs on the first live day; they show the mechanism worked, not a rate.

## Related

- [[Explaining the project]]
- [[Milestones and timeline]]
- [[What jobhunt is]]
- [[Triage (graph)]]
- [[Application (graph)]]
- [[Test suite]]
