---
type: overview
tags: [jobhunt/overview, jobhunt/interview]
source: docs/interview-prep.md
aliases: [Interview prep, Pitch, Elevator pitch]
---

# Explaining the project

> **A summary of `docs/interview-prep.md`: the pitch, the whiteboard version, the numbers, six true stories and the practice questions — each linked to where the vault explains it.** Read the original to practise answers out loud.

## The pitch

**30 seconds.** A job-search automation rebuilt as a LangGraph application: one graph fetches ~115 boards in parallel (~19,000 postings in under 40 s); a second filters with free rules first, then an LLM extracts requirements and evidence, code computes the verdict, and a judge looks only at borderline cases (~25 cents a run, re-runs from cache). Each application answers the form from facts and a bank of past answers, asks only what is left in one pause, tailors the résumé with every claim checked, fills the real form and reads it back; it submits only with an explicit approval, at most once. Forms not published as data are read from the page, with one boxed read-only agent for the rest. Naukri is approved *before* Apply. A tracker sorts Gmail replies. A daily run calls it all and never submits; a local console takes every decision; each LLM step is measured on labelled cases.

**2 minutes** adds the *why*: the old script failed silently, couldn't parallelise safely, couldn't pause for approval. Then one paragraph per graph — see [[Discover (graph)]], [[Triage (graph)]], [[Application (graph)]], [[Answers (subgraph)]], [[Tailor (subgraph)]], [[Form agent]], [[Tracker (graph)]], [[Daily run]], [[Web console]].

## On a whiteboard, in seven boxes

1. **Sources fan-out** — a conditional edge returns one `Send` per board; each task upserts and returns a small health record ([[Send fan-out]]).
2. **Barrier + reducer** — `results: Annotated[list, operator.add]`; `collect` runs once ([[State and reducers]], [[Super-step]]).
3. **Rules funnel** — title, location, work mode, years, keyword score; free and deterministic ([[Rules-first funnel]]).
4. **LLM facts → code verdict** — structured output, deterministic score ([[Structured output]]).
5. **Judge on the borderline** — scores 45–69 only; LLM nodes pure and cached ([[LLM-as-judge]], [[CachePolicy]]).
6. **Application thread** — checkpointed per attempt; `interrupt()` + `Command(resume=)` from any process ([[Checkpointer]], [[Interrupts]]).
7. **Answers subgraph** — `Send` per question → facts → Store → LLM + judge → one interrupt ([[Batched interrupt]], [[Answer bank]]).

## Numbers to remember

All in [[By the numbers]]: ~115 sources, 19,383 → 1,455 → 36, $0.25 per triage, 26 → 19 + 7, 0.85 reuse threshold, 15/15 read back, 3 acts before a send, 6/6 live applications confirmed, 100 % on the (saturated) eval sets, 444 + 5 tests.

## Six stories

1. **The run that would have ended silently.** A spike of LangGraph 1.2's node `error_handler` showed it runs as a hidden node with no outgoing edges: if *every* fetch failed, nothing triggered `collect`, so the run ended with no records. Fix: the handler returns `Command(goto="collect")`; also an explicit `retry_on` replaces the default, so timeouts had to be listed. Lesson: spike unfamiliar features and test the worst case. → [[Error handlers]], [[ADR-012-fan-out-failures]], [[Spikes]]
2. **Parallel wasn't faster.** A cached re-run still took 46 s; `cProfile` showed 30 s in commits and 15 s in HTML decoding — every run rewrote 19,000 rows with full descriptions. Descriptions moved to their own table, rows written only when changed, `synchronous=NORMAL`, a fast unescape path: 52 → 37 s, 46 → 12 s. Lesson: async hides waiting, not work. → [[ADR-011-postings-out-of-state]], [[table-job_texts]]
3. **Four prompt versions, guarded by an eval set.** The "dealbreakers" rule went from missing a clearance requirement (v1), to over-flagging "communication skills" (v2), to a closed list of six kinds (v3), to "a profile written in a language shows it" (v4). Each bump of `PROMPT_VERSION` re-keys the cache and the verdict stamp. 8/8 correct, and reading real outputs caught what the set didn't. → [[Prompt version]], [[triage-prompts]]
4. **The setting that was silently ignored.** A reworded question scored 0.488 in the bank. The SQLite Store reads `text_fields`, not the documented `fields`, and silently embedded the whole JSON value. Fixed config, `index=["question"]` on writes, a test that only the question is embedded: 0.913. Lesson: check what the library actually did. → [[Embedding index]], [[answers-bank]]
5. **The test page that agreed with me.** The first live dry run read back 13/15: Greenhouse removes the file input after upload, and a race select appears only after another question the API doesn't list. The fixture had copied the author's assumptions. Two fixes; the fixture now copies live behaviour; 15/15. Because read-back fails closed, the bug was a refused form, not an application without a résumé. → [[Read-back]], [[Fail closed]], [[Test fakes and fixtures]]
6. **The security header that broke every button.** Hardening the console with `Referrer-Policy: no-referrer` made Chrome send `Origin: null` on form posts, which the anti-forgery check correctly refused. Tests passed because the test client sends no `Origin`. Fix: `same-origin`, plus a test posting the way Chrome does. Lesson: security controls interact; test in the client that matters. → [[Content Security Policy]], [[ADR-044-console-redesign]]

## Practice questions (topics)

| Section | Questions cover | Read |
|---|---|---|
| Project | why LangGraph not a script + cron; is this an agent; what it produces; using AI to build it | [[ADR-001-graph-api]], [[Workflow vs agent]] |
| LangGraph | execution model; reducers; parallelising 115 sources; one failing task; state vs context vs config; the LLM cache; human approval; time travel; testing; checkpointer vs Store; subgraph pauses; subgraph-as-node vs called; bounding loops; side effects; 30-minute nodes; Naukri approval; classifying many emails; evaluating LLM parts; why the daily run isn't one graph; own server vs Agent Server; a dashboard without a framework; a safe Apply button; why the page isn't in state | [[Learn MOC]], [[Concepts MOC]] |
| LLM engineering | why not ask for a score; reliable structured output; LLM-as-judge; knowing decisions are good; model-agnostic; injection and hallucination; no invented answers; no invented résumé claims; rules before the judge | [[Triage (graph)]], [[Tailor (subgraph)]] |
| Reliability, cost | idempotent writes; where retries happen; a performance problem; controlling LLM cost | [[RetryPolicy]], [[LLM budget]] |
| Privacy / safety | keeping personal data out; rewriting text with private values; the form holds what you approved; testing browsers offline; never sent twice; dying after the click; permission in context; steering the agent; agents in nodes; reading arbitrary forms | [[Privacy model]], [[Safety model]] |
| Trade-offs | SQLite vs Postgres; JDs out of state; limitations; scaling to many users | [[ADR-009-sqlite]] |

**Limitations the doc admits:** small fictional eval sets; no labelled eval yet for the résumé writer, its judge or the form agent; a lenient, costly judge; no cross-source de-duplication; board discovery checks existence not relevance; regex-heavy rules; account/captcha forms handed over; masked mail can still include a recruiter's name; the console is dark-only with plain SVG charts and its Apply button ignores caps.

**Scaling answer:** Postgres for domain data, checkpoints and store; graphs on LangGraph's server (`langgraph.json` already defines them); per-user settings in the database; embedding pre-filters and batch APIs; shared caches; shared rate limits. First to break: the single SQLite writer and the in-memory rate limiter.

## Built vs planned

Every milestone M0–M10 is built, plus "going live" and the console redesign. Not done yet at the time: Naukri's first live Apply, the installed Windows task, LangSmith uploads. See [[Milestones and timeline]].

## Before the interview

Run discover + triage, `show` a qualified and a skipped job, an `apply --top 1` with `review`/`answer`/`approve`/`history`, `answers list --search`, `tailor`, a Greenhouse and a Lever dry run, the form-agent tests, the console (with its CSP header), Studio, `pytest`. Rehearse: change `qualify_at` and explain why re-triage costs $0; add a board and fetch it with `--only`; explain what breaks without the `results` reducer. Read the walkthrough, `jd_summary.py`, the five `graph.py` files and ADRs 012, 014, 015, 020, 021, 022, 024.

## Related

- [[By the numbers]]
- [[Milestones and timeline]]
- [[What jobhunt is]]
- [[System architecture]]
- [[Code walkthrough summary]]
- [[Decisions MOC]]
