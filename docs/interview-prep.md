# Explaining jobhunt in an interview

What to say about this project, the numbers to remember, three true stories,
and practice questions with answers taken from the code. Facts match the
repository as of **M10** (all milestones) plus the first live day
(2026-12-01); update the numbers and the built-vs-planned table as things
change.

**How to practise:** read a question, answer it out loud, then open the answer.

Contents: [Pitch](#the-pitch) · [Architecture](#architecture) ·
[Numbers](#numbers-to-remember) · [Stories](#six-stories) ·
[Questions](#questions-and-answers) · [Built vs planned](#built-vs-planned) ·
[Before the interview](#before-the-interview)

---

## The pitch

### 30 seconds

> I rebuilt my job-search automation as a LangGraph application. One graph
> fetches about 115 company job boards in parallel and saves around 19,000
> postings in under 40 seconds. A second graph filters them with free rules
> first, and only then asks an LLM about fit. The model extracts requirements
> and evidence, code computes the verdict, and a second model judges only the
> borderline cases. A full run costs about 25 cents, and re-runs come from a cache.
> Each application then answers the job's form from my facts and a bank of my
> past answers, and asks me only what's left, in one pause. In parallel it
> tailors my résumé: a model rewrites, and code rules plus a judge check every
> claim against my master résumé before anything reaches the PDF. Then it
> fills the real application form in a browser, reads every field
> back, and I approve what the form actually holds. It submits only when I
> approve with an explicit flag, at most once, and anything uncertain comes
> back to me as a question. Forms that aren't published as data are read
> from the page by code, and one tightly boxed agent reads the few that code
> can't. On Naukri, where the questions only appear after you click Apply, I
> approve first, and the questions are answered only from what I approved or
> confirmed; anything else stops before it's sent and comes back to me. And a
> tracker graph reads my Gmail: rules drop what isn't about an application,
> an LLM sorts the rest a few emails per call, every answer is checked
> against its own email, and code ties each reply to the right application.
> A daily run calls it all every morning and never submits; I decide in a
> small local web console. And each LLM step is measured on labelled cases
> through LangSmith's evaluator API.

### 2 minutes

> I had a working rules-only Python pipeline for my job search. It worked, but
> failures were silent: a board that was down returned an empty list, which
> looked like "no jobs". It also couldn't pause for my approval and resume
> later. I rebuilt it on LangGraph, milestone by milestone, with tests and a
> decision record for each choice.
>
> The **discover** graph fans out with LangGraph's `Send` to about 115 sources.
> Each source has its own retry policy, timeout and error handler, so one broken
> board becomes one health record instead of a failed run. Postings go straight
> to SQLite from each parallel task, so 135 MB of text never enters graph state.
>
> The **triage** graph is a funnel. Title rules cut 19,383 postings to 1,455.
> Location, years and keyword rules cut those to 36. Only those 36 reach a
> cheap LLM, which returns structured facts: each requirement, whether my
> profile meets it, and the evidence. Code turns that into a score and a
> verdict. A stronger model judges only the borderline band. Answers are cached
> with LangGraph's `CachePolicy`, so re-checking everything is free.
>
> Each **application** is a checkpointed LangGraph thread. It pauses with
> `interrupt()` for my approval, and a later command in a separate process
> resumes it. The approval is bound to a hash of exactly what I saw.
>
> Inside it, an **answers** subgraph reads the posting's form and resolves every
> question in parallel: rules over a file of confirmed facts first, then my past
> answers in LangGraph's Store searched by meaning, then an LLM proposal that a
> judge must confirm. Legal, salary and diversity questions never go to an LLM.
> Whatever is left is asked in a single pause. On a real 26-question form it
> answered 19 and asked 7.
>
> In parallel, a **tailor** subgraph rewrites my résumé for the job as an
> evaluator-optimizer loop. The writer must cite which of my original bullets
> each new bullet states. Code checks the citations first — no new numbers, no
> tool the cited bullet doesn't mention, no borrowing between employers — and
> only then does a judge model look for inflated ownership or scope. Findings go
> back for one more round; whatever still fails goes back to my own wording, so
> nothing unchecked ever reaches the résumé. A real run took one round and cost
> under two cents.
>
> Then a **fill_form** node opens the real Greenhouse form in a browser,
> fills it from my approved answers only, waits for the page to
> settle and reads every field back; anything it can't read counts as wrong,
> and required fields it wasn't told about are reported, never guessed. It
> screenshots the form and never presses submit. My approval is bound to that
> read-back. On a live posting it read back 15 of 15 fields — after the live
> run caught two things my local test page had wrong.
>
> The **submit** is built for at most once. Every attempt is a row in SQLite;
> a partial unique index allows one blocking attempt per job, so even two
> processes can't both claim it. The node's first lines read that row, so if
> a click was ever recorded it never clicks again. It records the click
> *before* making it. It refills the form and refuses unless it reads back
> exactly what I approved. If no confirmation appears, it asks me whether it
> went through instead of retrying. And the permission to submit lives in
> the run's context, not the saved state, so a scheduled job can prepare an
> application but never send one.
>
> Most companies don't use Greenhouse, so other forms are **read from the
> page**: code walks the page the way a screen reader names fields, and the
> fields become the questions. Where code can't name a field, a **form
> agent** reads the page with read-only tools and answers only with field
> keys and ids of text it was shown, which code then checks. It can't type
> or submit anything, so a page that tries to instruct it gets nowhere.
> Sites that want an account or show a captcha are handed to me.
>
> **Naukri**, India's biggest job site, is harder: no API, it only answers a
> logged-in browser, and its questions only appear *after* you click Apply,
> in a chat drawer where the last answer applies. So the search runs in my
> own logged-in Chrome as a long discover node with an idle timeout that
> heartbeats refresh, and I approve *before* the Apply click, which is
> recorded first because it may be the application itself. In the drawer,
> only my approved answers, rules over my facts and my saved answers may
> answer. Anything else closes the drawer before its Save. I checked that
> this sends nothing on the 14 drawers my old system had closed, and the code
> re-checks it every time by reading the job page again. The question then
> comes back to me, and the thread loops to a new approval.
>
> Finally a **tracker** graph reads my Gmail since its last run. Rules look at
> sender, subject and snippet only; mail that isn't about an application is
> never downloaded. The rest goes to a cheap model a few emails per call, as
> masked excerpts, and each answer must quote its own email, which catches a
> model mixing two emails up. Code, not the model, ties each mail to an
> application, and a job's stage only moves forward.
>
> A **daily run** ties it together: plain Python that calls each graph in
> order with its own time limit, starts the best applications within the
> day's caps, never submits, and records what waits for me. A **local web
> console** answers every pause through the same functions as the CLI; if
> the daily run is busy with that application, my decision is queued, except
> a live approval, which must happen while I'm watching. Its overview shows
> what was applied and what wasn't, counted by job, and any job has an Apply
> button that prepares an application and stops at my approval. It's plain
> server-rendered pages with no front-end framework, locked down by a
> Content-Security-Policy.

---

## Architecture

The graphs never call each other: they share the database. Each fan-out is
followed by a node that runs once after every parallel task (the super-step
barrier).

```mermaid
flowchart LR
    subgraph D["discover graph"]
        P[plan_sources] -- "Send x 115" --> F[fetch_source]
        F --> C[collect]
        C -- "Send: new boards" --> F
        C --> FD[finish]
    end
    subgraph T["triage graph"]
        S[select_jobs] --> R[apply_rules]
        R -- "Send x 36" --> A["assess_fit (LLM fast, cached)"]
        A --> RV[review: code verdict]
        RV -- "Send x borderline" --> J["judge (LLM judge, cached)"]
        J --> FT[finish]
    end
    subgraph AP["application graph (one thread per attempt)"]
        L[load_job] --> TA["tailor subgraph (called): rewrite → rules → judge → loop ≤ 2 → PDF"] & RF["read_form: the page's questions (form agent if needed)"]
        RF --> AN["answers subgraph: facts, Store, LLM + judge, one pause"]
        TA --> FF["fill_form: browser fills, reads back, never submits"]
        AN --> FF
        FF --> PR[prepare]
        PR --> APP{{"approve (pause)"}}
        APP --> SU[submit] --> RE[record]
        PR -.-> HO{{"handoff (pause): you apply"}} -.-> RE
    end
    DB[("SQLite: jobs, verdicts, health, applications")]
    ST[("Store: answer bank, vector index")]
    AN <--> ST
    F -- postings --> DB
    DB --> S
    RV --> DB
    DB --> L
    RE --> DB
```

### On a whiteboard, in seven boxes

1. **Sources fan-out.** A conditional edge returns one `Send` per board. Each
   task fetches, normalises and upserts its jobs, then returns a small health record.
2. **Barrier + reducer.** `results: Annotated[list, operator.add]` merges the
   records. `collect` runs once, writes health and finds new boards.
3. **Rules funnel.** Title, then location, work mode, years and keyword
   score. All free and deterministic, each with evidence.
4. **LLM facts → code verdict.** Structured output (requirements,
   met/partial/no, evidence, dealbreakers), then a deterministic score and thresholds.
5. **Judge on the borderline.** A second model, same rubric, only for scores
   45–69. Every LLM node is pure and cached.
6. **Application thread.** Checkpointed per attempt; `interrupt()` waits for
   your approval; any later process resumes it with `Command(resume=...)`.
7. **Answers subgraph.** `Send` per form question → facts rules → Store
   (exact, or similar + compatible) → LLM + judge → **one** interrupt for the
   rest; your answers saved to the Store for every later thread.

---

## Numbers to remember

Measured on real runs. Interviewers trust specific numbers you can explain.

| Number | What it is |
|---|---|
| **~115** | sources per sweep: 111 ATS boards, 3 remote feeds, 1 board found automatically |
| **19,383** | postings saved per sweep |
| **52 s → 37 s** | full network sweep, after profiling and fixing database writes |
| **46 s → 12 s** | re-run on the same day (cached responses) |
| **243 → 25 MB** | HTTP cache after compressing responses |
| **$0.25** | a full triage run; the judge is $0.22 of it |
| **20 s · $0** | re-checking all 19,383 jobs with every LLM answer from the cache |
| **8 / 8** | labelled eval cases correct, after 4 prompt versions |
| **3 runs** | a paused node runs for one decision: first pause, invalid answer, valid answer |
| **26 → 19 + 7** | a real application form: questions answered from facts and rules, and asked in one pause (none guessed) |
| **0.85** | similarity needed to reuse a saved answer for a reworded question; real paraphrases scored 0.68–0.79, identical wording 0.95–1.00 |
| **0.488 → 0.913** | the score for a reworded question in the bank's test, before and after fixing one silently ignored setting (story 4) |
| **1 round · $0.0146** | tailoring a real résumé: one rewrite, rules passed, the judge supported every item; one-page PDF |
| **15 / 15** | fields read back as approved on a live Greenhouse form (13 / 15 on the first run, before two fixes the live run revealed) |
| **1 of 13** | questions on that live form that had to be asked; facts and the answer bank answered the rest |
| **3 acts** | needed before anything is sent: `apply --live`, the `[submit] enabled` switch, `approve --submit` with the company name typed |
| **4 / 4** | real ATS forms read by code alone (Lever, Ashby, Workable named every required field; SmartRecruiters' bot check handed to me), after six fixes the live read showed |
| **0** | model calls to read those forms; the agent runs only where code can't name a field |
| **9 / 9** | Naukri drawers the old system closed before their last Save that still offer "Apply": closing sends nothing (the 3 it applied to show "Applied") |
| **3 / 23 → 7 / 10** | Naukri postings qualified by rules when judged on card snippets, vs with full descriptions: so a new posting is saved only with its description |
| **20 + 3** | real Naukri job pages read: Apply, or "Apply on company site" (handed to me, nothing clicked) |
| **100 %** | the first evaluation run: fit 8/8, answers 12/12 with a 0 % false-answer rate, mail 14/14 (also 42/42 with all 14 emails in one call, three times), ~$0.02 |
| **6 / 6** | live applications on the first live day (5 Greenhouse, 1 Workable), each sent only after my approval and confirmed |
| **4 of 5** | Greenhouse security codes read from my Gmail and typed in by jobhunt; the first I typed by hand, and it exposed a bug (the company was named only in the subject) |
| **119 → 63 + 56** | first run of the tracker on my real inbox: emails fetched, dropped by rules without downloading their bodies, sorted by the LLM |
| **4** | companies' thank-you mails the tracker later tied to their applications, by code |
| **20 → 10** | application attempts vs jobs on the first live day: why the dashboard counts by job (a job's latest attempt) and the Applications page by attempt |
| **0** | inline scripts, styles or event handlers in the console's pages: one local stylesheet and one script, enforced by its CSP and a test |
| **444 + 5** | offline tests (incl. real headless Chrome against local copies of the forms and of Naukri, submit and the agent included) + live tests against the real models |

### The triage funnel

| Jobs | Stage |
|---:|---|
| 19,383 | postings considered |
| 1,455 | pass the title rules (regex on titles only, milliseconds) |
| 36 | pass location, work mode, years and keyword rules → LLM fit assessment |
| 22 | borderline scores → the judge |
| 22 + 18 | qualified, plus jobs flagged for a human to decide |

---

## Six stories

For "tell me about a hard bug", "a time you measured before optimising", "how
do you work with LLMs" and "a time a test caught something". Each one really
happened in this project.

### 1. The run that would have ended silently

- **Situation.** The discover graph fans out to ~115 sources in parallel. One
  failing source must not fail the run, so I used LangGraph 1.2's node-level
  `error_handler` to turn a failure into a health record.
- **Task.** Before building on a new feature, I wrote a small spike script to
  check its exact behaviour with retries, timeouts and `Send`.
- **Action.**
  - The spike showed that the error handler runs as a hidden node with no
    outgoing edges.
  - When some tasks failed, the next node still ran, triggered by the
    successful ones. When every task failed (no network), nothing triggered it,
    so the run would end with no records and no summary.
  - The fix: the handler returns `Command(update=..., goto="collect")`.
  - I also found that an explicit `retry_on` replaces LangGraph's default rule,
    so timeouts stopped being retried until I listed them.
- **Result.** A test now simulates "network down": every source is recorded as
  an error, and the summary still prints.
- **Lesson.** Spike unfamiliar framework features in isolation, and test the
  worst case (everything fails), not just the mixed case.

### 2. Parallel wasn't faster

- **Situation.** The first real sweep took 52 s, and a cached re-run still took
  46 s, although it barely touched the network.
- **Task.** Find the real bottleneck instead of guessing.
- **Action.** `cProfile` showed 30 s in database commits and 15 s in HTML
  decoding. Every run rewrote all 19,000 rows with their full descriptions
  (~135 MB) just to update a "last seen" time. I:
  - moved descriptions to their own table;
  - wrote a row only if it changed or its last-seen date was from an earlier day;
  - used SQLite `synchronous=NORMAL` for data that can be fetched again;
  - replaced 4 million per-entity unescape calls with a fast pass for the
    common entities.
- **Result.** 52 → 37 s for a network run and 46 → 12 s for a re-run. The cache
  file went from 243 to 25 MB once responses were compressed.
- **Lesson.** Async parallelism hides waiting, not work. Profile first.

### 3. Four prompt versions, guarded by an eval set

- **Situation.** The fit assessment flags "dealbreakers", which cap the score.
  I built a 10-case labelled set of fictional postings and a fictional profile,
  re-run with one command for about a cent.
- **Task.** Make dealbreakers catch real hard requirements without over-flagging.
- **Action.**
  - **v1** said "requirements the candidate clearly cannot meet". The model
    ignored a required security clearance, because the profile didn't say the
    candidate lacked one.
  - **v2** said silence means not met. On real data it then flagged
    "communication skills".
  - **v3** limited dealbreakers to a closed list of six kinds. That left
    "English not shown" on profiles written in English.
  - **v4** added "a profile written in a language shows it".
  - Each version bumps `PROMPT_VERSION`, which is part of the cache key and of
    the stamp that triggers re-triage.
- **Result.** 8 of 8 labelled cases correct, and the dealbreakers in real output
  are sensible. Re-reading real outputs through `jobhunt show` caught what the
  eval set didn't.
- **Lesson.** Give a model a closed list for narrow rules, keep a labelled set,
  and read real outputs, not only scores.

### 4. The setting that was silently ignored

- **Situation.** The answer bank uses LangGraph's Store with an embedding
  index, so "How soon can you join?" can find my answer to "When can you
  start?". A test saved one question and searched with a reworded one.
- **Task.** The test failed: score 0.488, far below the reuse threshold.
  Embeddings of two near-identical questions should score around 0.9.
- **Action.**
  - I printed what was actually embedded. It wasn't the question: it was the
    whole stored JSON (question, answer, source, date).
  - The generic index config documents a `fields` key; the SQLite store reads
    `text_fields`. An unknown key is ignored without any error, so the store
    fell back to embedding everything.
  - Fixed the config, also passed `index=["question"]` on every write, and
    added a test that only the question is embedded.
- **Result.** 0.488 → 0.913 for the same pair. My earlier spike had reported
  0.861 and looked fine, because a short value hid the problem.
- **Lesson.** "It works" is not "it works for the reason I think". Check what
  a library actually did, and pin it with a test that would fail otherwise.

### 5. The test page that agreed with me

- **Situation.** The form filler passed every test against a local copy of a
  Greenhouse form I had built from probing live pages.
- **Problem.** The first dry run on a live posting read back 13 of 15
  fields. The résumé "wasn't attached", and race wasn't filled.
- **What I found.** The failure snapshot showed Greenhouse *removes* the file
  input once a file is chosen and shows the name elsewhere; my read-back
  looked at an input that no longer existed. And the race select only
  appears after a Hispanic/Latino question that the form's API doesn't list.
  My test page had copied my assumptions, so it agreed with my code.
- **Result.** Two fixes, and the test page now copies the live behaviour too.
  The next live run read back 15 of 15. Because the read-back fails closed,
  the bug showed up as a refused form, not as an application with no résumé.
- **Lesson.** A fixture is only as good as what you observed. Run against
  the real thing early, keep a snapshot of every failure, and feed what you
  learn back into the fixture.

### 6. The security header that broke every button

- **Situation.** I redesigned the console and hardened it: a
  Content-Security-Policy, and `Referrer-Policy: no-referrer` so the job sites
  it links to learn nothing about it. Every test passed.
- **Problem.** In a real browser, every button (Apply, Approve, Save answers)
  answered "a form from another site", the console's own anti-forgery error.
- **What I found.** Under `no-referrer`, Chrome sends `Origin: null` with a
  form post. My forgery check refuses a null origin, correctly, since that's
  what a sandboxed foreign page sends. One hardening step disabled another.
  The test client sends no `Origin` header at all, so the tests never saw it.
- **Result.** `same-origin` instead: our own pages keep their real origin, and
  outside sites still get nothing. A new test posts the way Chrome does
  (own origin accepted, `null` refused) and checks the header on every page.
- **Lesson.** Security controls interact; test them together, and in the
  client that matters. A test client that doesn't behave like the browser
  can hide a whole class of bug.

---

## Questions and answers

### Project

<details><summary><b>Why LangGraph instead of a Python script and a cron job?</b></summary>

The old version *was* a script, and it hit three limits. Failures were silent.
Steps couldn't run in parallel safely. And it couldn't pause for my approval and
pick up days later. LangGraph gives those as primitives: `Send` for fan-out;
per-node retry, timeout, error-handler and cache policies; checkpointers and
`interrupt()` for durable human-in-the-loop. The graph is also something I can
draw, test node by node, watch in Studio and trace.

- **In the code:** `discover/graph.py`, `triage/graph.py`, `apply/graph.py`; ADR-001.
- **Likely follow-up:** "What would you lose without it?" You'd hand-write a
  scheduler, retry loops and a state store for paused runs, and lose Studio and tracing.
</details>

<details><summary><b>Is this an agent?</b></summary>

Mostly no, on purpose. It's a **workflow**: I decide the steps, and LLMs are
nodes inside it that do narrow jobs like extracting requirements or judging a
borderline case. Agents choose their own next step, which is great for
open-ended tasks but bad for actions with side effects like submitting an
application. There is one real agent: a form-reading agent for application
forms code can't read. It only reads: no tool can type or submit, and its
answer is field keys and ids of text it was shown, checked by code.

- **In the code:** ADR-002 (hybrid workflow), ADR-033, `apply/form_agent.py`.
- **Likely follow-up:** "When would you use an agent?" When the steps can't be
  known in advance and a wrong step is cheap or reversible.
</details>

<details><summary><b>What does it actually produce, and how well does it work?</b></summary>

A full sweep saves about 19,400 postings from ~115 sources in about 37 seconds.
Triage narrows them to about 22 qualified jobs plus 18 for me to decide, for
about $0.25. Every verdict is explainable: for one job I can see the rule
evidence, each requirement with the profile evidence, and the judge's
reasoning. Applications then wait for my approval in their own saved threads.
On a labelled set of 10 postings the LLM stage gets all 8 clear-cut cases right.

- **In the code:** `jobhunt triage`, `jobhunt show <id>`, `jobhunt eval-triage`, `jobhunt pending`.
- **Likely follow-up:** "Is 10 cases enough?" No. It's a regression guard for
  prompt changes. The plan is LangSmith datasets with evaluators, using my
  approve/reject decisions (now recorded per application) as labels.
</details>

<details><summary><b>Did you use AI to build this?</b></summary>

Answer honestly. For example: yes, I used an AI coding assistant as a pair
programmer. I set the requirements and made the design decisions, which are
recorded as decision records. I ran and debugged every milestone against real
data, and I can walk through and change any part. Then prove it: change a gate
or a threshold live, or explain a test.

- **Likely follow-up:** "Show me something you'd change." Pick one from the
  limitations question and say how you'd do it.
</details>

### LangGraph

<details><summary><b>How does LangGraph actually execute a graph?</b></summary>

In **super-steps**. Every node that's ready runs, in parallel if there are
several. Then all their updates are applied to the state together, and then the
edges decide which nodes run next. A super-step is transactional: if one task
raises and nothing handles it, none of that step's updates are applied.
Parallel updates arrive in no fixed order, so anything that merges them must
not depend on order.

- **In the code:** chapter 01; the `results` reducer in `discover/state.py`.
- **Likely follow-up:** "So how do you wait for all parallel tasks?" A normal
  edge from the fanned-out node to the next one. That node runs once, in the
  next super-step, after all tasks.
</details>

<details><summary><b>What's a reducer, and why did you need one?</b></summary>

A reducer decides how an update combines with the existing value of a state
key. The default is replace. In discover, 115 parallel tasks each write
`{"results": [their record]}` in the same super-step. Without a reducer
LangGraph raises `InvalidUpdateError`, because it can't know which write wins.
With `Annotated[list, operator.add]` the lists are concatenated. In triage I
also wrote a custom reducer, `add_counts`, that sums counters per key.

- **In the code:** `discover/state.py` (`results`), `triage/state.py` (`add_counts`), `apply/state.py` (`events`).
- **Likely follow-up:** "Another built-in reducer?" `add_messages` for chat
  history: it appends and updates by message id.
</details>

<details><summary><b>How did you parallelise 115 sources?</b></summary>

A conditional edge can return a list of `Send("fetch_source", payload)` objects
instead of a node name. Each `Send` starts one task of that node with its own
private input (a `FetchTask`: one source and the run id), and all of them run
in the same super-step. `max_concurrency=16` caps how many run at once. A
per-host throttle keeps us polite to each API. I also interleave sources by ATS,
so the 16 slots aren't all waiting in one host's queue.

- **In the code:** `dispatch()` in `discover/nodes.py`, `HostThrottle` in `core/http.py`, `registry.interleave()`.
- **Likely follow-up:** "Why not asyncio.gather in one node?" You'd lose
  per-task retry, timeout and error policies, the per-task health records and
  the per-task traces.
</details>

<details><summary><b>What happens when one parallel task fails?</b></summary>

I split failures three ways:

- **Expected outcomes**, like a 404 for a board that moved, are caught in the node and returned as data.
- **Transient failures** (429, 5xx, timeouts) are raised and retried by a
  `RetryPolicy` with an explicit `retry_on`.
- **Anything still failing** goes to the node's `error_handler`. It gets the
  failed task's own input plus a `NodeError`, and returns an "error" record
  that replaces the failed update. The other tasks never notice.

- **In the code:** `FETCH_RETRY` and `error_handler=fetch_failed` in `discover/graph.py`; ADR-012.
- **Likely follow-up:** "Any surprises?" Two: the handler runs as a node with
  no edges, so it must route with `Command(goto=...)`. And an explicit
  `retry_on` replaces the default rule that retries timeouts. That's story 1.
</details>

<details><summary><b>State, context and config: what goes where?</b></summary>

- **State** is the work in progress: it changes every step and is what a
  checkpointer saves.
- **Context** holds per-run dependencies passed to `invoke(context=...)`: my
  services object (models, budget, databases) and the HTTP client. It isn't
  checkpointed, which is why tests can inject fakes through it.
- **Config** is plumbing: thread id, `max_concurrency`, callbacks, metadata.

The rule I follow: anything that must survive a pause goes in state. For
example, an application's `mode` (dry run or live) is fixed in state when the
thread starts.

- **In the code:** `core/context.py`; `apply/state.py` (`mode`).
- **Likely follow-up:** "Why not global singletons?" Tests and Studio need to
  swap them, and context makes the dependencies explicit per run.
</details>

<details><summary><b>How does the LLM cache work, and when is it safe?</b></summary>

LangGraph's `CachePolicy` on a node takes a `key_func` over the node's input,
and I compile with a persistent `SqliteCache`. On a hit the node body doesn't
run at all: the stored update is replayed. My key holds everything that changes
the answer: job id, title, company, location, a hash of the description, a hash
of my masked profile, the model name and the prompt version. It's only safe
because the LLM nodes are **pure**; all database writes happen in the next
node. And failures are never cached, which is why the budget stop is raised
rather than returned.

- **In the code:** `fit_cache_key` in `triage/nodes.py`, `triage/graph.py`, ADR-015, `scripts/spikes/cache_policy_send.py`.
- **Likely follow-up:** "Proof it works?" Re-checking all 19,383 jobs took 20 seconds and cost $0.0000.
</details>

<details><summary><b>How does human approval work? (checkpointers and interrupts)</b></summary>

Each application attempt is its own thread (`job:<id>:<n>`), saved by an async
SQLite checkpointer with `durability="sync"`. The graph builds a packet, then
calls `interrupt(payload, response_schema=Decision)`. The thread is saved and
the process exits. Days later, `jobhunt approve 7` (a different process) reads
the payload from the checkpoint and resumes with `Command(resume=...)`. The
paused node runs again from its first line, and this time `interrupt()` returns
my validated answer. So interrupt nodes only build payloads; side effects live
in separate idempotent nodes after the pause.

- **In the code:** `apply/nodes.py` (`approve`, `submit`), `apply/driver.py` (`start`, `decide`); ADR-018, 020; `scripts/spikes/interrupt_resume.py`.
- **Likely follow-up:** "What if two processes resume at once, or the answer
  is wrong?" A lease taken with a conditional SQL UPDATE stops a second runner.
  An invalid answer fails the pydantic schema, nothing is saved, and the thread
  keeps waiting. An approval for a different packet hash triggers another interrupt.
</details>

<details><summary><b>What is time travel, and did you use it?</b></summary>

Every checkpoint is kept, so I can list a thread's history and read the state
at any point: `jobhunt history 7 --at <checkpoint>`. Replaying from an old
checkpoint re-runs the steps after it, and my spike showed that answers already
given are replayed too. Answering differently needs a fork: `aupdate_state`
writes a new branch first. A test shows a fork re-running the node that writes
the database row. That's why the CLI only reads history for application
threads: once submits exist, a fork could submit.

- **In the code:** `driver.history()`, `driver.state_at()`; `test_history_and_a_fork_rerun_side_effects`; chapter 07.
- **Likely follow-up:** "How do you recover from a crash?" `ainvoke(None,
  config)` continues from the last checkpoint, and finished steps don't re-run
  (`jobhunt continue`).
</details>

<details><summary><b>How do you test a LangGraph application?</b></summary>

At three levels:

- **Plain functions** (gates, fetchers, scoring) get ordinary unit tests.
- **Whole graphs** run end to end with fakes injected through the runtime
  context: an `httpx.MockTransport` replaying synthetic board responses, and a
  fake chat model. LangChain's fake doesn't support tool calling, so I
  subclassed it, and I made it answer *by content*: parallel tasks call the
  model in no fixed order, so a queue of answers would give job A's answer to
  job B. Application tests open a new checkpointer connection for each step,
  exactly like separate CLI processes.
- **Live tests** make one real call per model role, plus the labelled eval set.

- **In the code:** `tests/fakes.py` (`RoutedFakeChatModel`), `tests/http_fakes.py`, `tests/test_triage_graph.py`, `tests/test_application.py`.
- **Likely follow-up:** "What do the graph tests assert?" Verdicts, database
  rows, retry counts, cache hits, pauses and resumes, crash recovery, and that
  a budget stop leaves jobs pending and retries them the next day.
</details>

<details><summary><b>Checkpointer vs Store: what's the difference?</b></summary>

The checkpointer is **short-term** memory: the state of one thread, saved
automatically after every super-step, so that thread can pause and resume.
The Store is **long-term** memory: JSON documents under a namespace and key,
shared by every thread, written only when my code calls `aput`. Each job
application is its own thread, so an answer I give for one company has to live
in the Store to be found by the next. The Store has an embedding index, so
`asearch` finds a saved question by meaning, with a score.

- **In the code:** `answers/bank.py`, `apply/driver.py` (`open_store`, `compile(checkpointer=..., store=...)`); chapter 09.
- **Likely follow-up:** "Why is the embedding model in the namespace?"
  Vectors from two models aren't comparable; switching models starts a new
  namespace, and a `reindex` command copies the answers over.
</details>

<details><summary><b>How does a subgraph pause the parent, and why one pause for many questions?</b></summary>

The answers subgraph is a compiled graph added as a node, compiled without a
checkpointer, so it's saved inside the application's thread. Its input and
output schemas decide what crosses over: it reads `job`, returns only
`answers`. When it calls `interrupt()`, the parent pauses too: the parent's
`next` is `("answers",)` and its interrupts carry the payload, so the CLI
resumes the parent by its thread id. Finished work isn't repeated: not the
per-question tasks, and not the parallel résumé branch.

Each question is resolved in a parallel `Send` task, but none of them pauses.
They all return `ok`, `ask` or `skip`; one node after the fan-in asks me
everything left in **one** interrupt, and validates the whole reply, re-asking
with per-question errors. Seven pauses for seven questions would mean seven
partial answers and repeated resumes.

- **In the code:** `answers/graph.py`, `answers/nodes.py` (`ask_you`), `apply/graph.py`; ADR-023; chapter 10.
- **Likely follow-up:** "Why not make the answers its own thread?" Two threads
  per application would have to be kept in step; a subgraph shares the
  parent's thread, checkpointer and store for free.
</details>

<details><summary><b>When do you add a subgraph as a node, and when do you call it from a node?</b></summary>

Add it as a node when it works on the parent's own keys: the answers subgraph
reads `job_id`, `job`, `channel` and writes `answers`, declared with
input/output schemas, and it pauses inside. Call it from a node when the
schemas differ: the tailor graph's state is drafts, findings and a round
counter, so the application's `tailor` node invokes it and maps state in and
out, adding its own `events` line. What carries over without passing it: the
run's context, the checkpointer (the child's steps land in the parent's thread
under `tailor:<task id>`) and tracing. I checked that with a spike before
relying on it, including the expensive part: when the parallel answers branch
pauses and the thread resumes, the finished tailor call is not re-run.

- **In the code:** `tailor` in `apply/nodes.py`, `scripts/spikes/subgraph_in_node.py`, ADR-023 vs ADR-026.
- **Likely follow-up:** "Can a called subgraph pause?" Yes, but on resume the
  calling node restarts from its first line, so the mapping code must stay
  free of side effects.
</details>

<details><summary><b>How do you bound a loop in a graph?</b></summary>

A counter in state and a routing function that reads it:
`"rewrite" if state["round"] < state["max_rounds"] else "compose"`. The limit
is copied into state when the run starts, so a config change can't stretch a
run in progress. `recursion_limit` is the backstop, not the plan. And the loop
needs a defined ending for "never converged": here, failing items revert to
the original text.

- **In the code:** `route_after_check` in `tailor/nodes.py`.
</details>

<details><summary><b>Where do side effects go in a LangGraph graph?</b></summary>

In their own nodes, placed so that re-running them is safe. `fill_form`
drives a browser, so it sits after the join and before `prepare`, never
inside the approval node: code before `interrupt()` runs again on every
resume, so a browser there would refill the form every time I looked at the
packet. `prepare` stays a pure function of state, which keeps the packet hash
cheap to rebuild. A dry-run fill changes nothing on the site, so a crash
mid-fill is fixed by running the node again. Environment failures (browser
busy, Chrome not running) raise and stop the run; form problems become data
in the packet.

- **In the code:** `fill_form` in `apply/nodes.py`, ADR-029.
- **Likely follow-up:** "And the real submit?" It can't be repeated blindly:
  M6b writes "submit clicked" before the click and never clicks twice.
</details>

<details><summary><b>A node that runs for 30 minutes: how do you time it out?</b></summary>

Not with a fixed cap. The Naukri scan reads a dozen search pages and dozens of
postings with human-paced pauses, so any `run_timeout` short enough to catch a
hung page would kill a healthy scan. LangGraph's `TimeoutPolicy` also has an
`idle_timeout`; with `refresh_on="heartbeat"`, only `runtime.heartbeat()`
restarts it, and the node calls it after every page that loads. A hung page
stops the beats and the node is cancelled; the error handler records it, and
the postings saved page by page are kept. Progress goes out on the `custom`
stream through `runtime.stream_writer`, which the CLI prints.

- **In the code:** `scan_site` in `discover/nodes.py`, `site_timeout()` in `discover/graph.py`, ADR-035.
- **Likely follow-up:** "Why not `refresh_on="auto"`?" It counts other graph
  events as progress; I wanted only a loaded page to count.
</details>

<details><summary><b>Naukri shows its questions only after Apply. How do you get approval?</b></summary>

I approve before the click, and the click is recorded first, because for a
job with no questions the Apply click is the application. In the drawer, an
answer may come only from what I approved, rules over my confirmed facts, or
my saved answers: never an LLM, because I wouldn't have seen it. Anything else
closes the drawer before its Save. That counts as "not sent" only with
evidence: the code reads the job page again, and it must offer "Apply"; I
checked that rule on 14 drawers the old system had closed. The question then
goes into the thread and it loops back to me: answer it, approve a new packet,
apply again.

- **In the code:** `_apply_on_naukri` and `_drawer_answerer` in `apply/submit.py`, `attempts.withdrawn`, ADR-036.
- **Likely follow-up:** "Why a second answers node?" The way out of `answers`
  is a join with `tailor`, and a join only fires when both have finished
  since it last fired. `tailor` won't run again, so routing back into
  `answers` would wait forever; the same subgraph under a second name has a
  plain edge out.
</details>

<details><summary><b>How do you classify a lot of emails with an LLM, cheaply and safely?</b></summary>

Rules first: sender, subject and Gmail's snippet decide whether a mail is
about an application at all, so most of the inbox is never downloaded, let
alone sent to a model. The rest goes in batches of six per call, one `Send`
per batch, a few batches in parallel. Batching saves tokens but has two
failure modes single calls don't: an item left out, and cross-talk, one
email's answer written on another. So every answer must name its email's id
exactly once and quote that email word for word; anything that fails is
asked again alone, and never used unchecked. The model only says what kind
of mail it is and what company it names; code decides which application
that is, and ambiguity goes to me.

- **In the code:** `tracker/prompts.py: check`, `tracker/nodes.py: classify`, ADR-037.
- **Likely follow-up:** "Why not the batch API?" It's half price but returns
  in hours; this runs while I watch, and the screen already removes most of the volume.
</details>

<details><summary><b>How do you evaluate the LLM parts?</b></summary>

Three suites of labelled, fictional cases: postings for the triage step,
questions for the answer proposals, emails for the tracker. Each suite's
target calls the production function itself, which I split out of the nodes
for this, so the eval runs the same lines the graph runs. Evaluators are code,
because every expected answer is known; for answers I track the false-answer
rate apart from accuracy, since a wrong answer under my name costs far more
than a question to me. It runs on LangSmith's `aevaluate`: locally by default,
or as a LangSmith experiment with a flag. Every run is saved and compared with
the last, so a prompt change shows up as flipped cases.

- **In the code:** `evals/suites.py`, `evals/harness.py`, ADR-041, chapter 17.
- **Likely follow-up:** "Everything scored 100 %; so?" Then the set is a
  regression guard, not a benchmark: it no longer tells good from better. The
  next cases come from real failures and adversarial inputs.
- **Gotcha worth telling:** with uploads off, LangSmith still traced the
  evaluators and the model calls inside the target to its servers; a test
  now fails if a local run makes any network request.
</details>

<details><summary><b>Why isn't the daily run one big graph?</b></summary>

Because an application thread lives for days and pauses for me, and an
interrupt inside a subgraph pauses its parent: as one graph, the whole run
would wait on my first approval. So the run is plain Python that calls each
graph, starts each application as its own top-level thread and leaves it
paused, and gives each step its own time limit. A step that fails is recorded
and the next one runs; the result is a status file and a notification.

- **In the code:** `runner.py`, ADR-039.
- **Likely follow-up:** "How do the run, the console and the CLI not collide?"
  A lease per thread; a decision made while the run holds it is queued, except
  a live approval, which has to happen in front of me.
</details>

<details><summary><b>Why your own web server instead of LangGraph's Agent Server?</b></summary>

The Agent Server gives threads, runs and interrupts over HTTP, and for many
users I'd use it. Here every decision must go through my driver's rules:
leases, the attempts table, a live approval needing two explicit acts and
never coming from a queue. One user on one machine with SQLite is a small
FastAPI app over the same functions as the CLI. It listens on 127.0.0.1 only,
checks the Host header (DNS rebinding) and a per-process form token (CSRF),
and escapes everything, because job titles and mail subjects come from the internet.
Since the redesign, a Content-Security-Policy allows only the console's own
script and stylesheet, so even a title that slipped past escaping couldn't run.

- **In the code:** `web/app.py`, ADR-040, ADR-044.
</details>

<details><summary><b>How did you build a dashboard without a front-end framework?</b></summary>

Server-rendered Jinja2 pages, one hand-written stylesheet and one small script,
all served by the console itself: no build step, no CDN. A store method returns
raw counts in one read; a small view model (`web/view.py`) turns them into what
the page draws, so templates only loop and print and the arithmetic has unit
tests. Charts are SVG computed on the server: a ring whose circumference is 100
makes each segment's `stroke-dasharray` its percentage, and funnel bars are
log-scaled so 21,000 postings and 6 sent fit one axis. Every form works with the
script off; the script only adds filters, search, relative times and the
tracker's live log.

- **Likely follow-up:** "Why not React?" One user, a handful of pages, and a
  page that can approve a live submit: hundreds of packages and an API layer
  would add risk and no capability I need.
- **In the code:** `web/view.py`, `web/static/`, `web/templates/_ui.html`, ADR-044.
</details>

<details><summary><b>An Apply button that starts a graph: how is that safe?</b></summary>

The button posts to `/job/start`, which creates the applications row first (so
the page can show the new `#id` at once) and runs the thread in a background
task until its first `interrupt()`. It never sends: a live attempt stops at the
approval, where sending still needs "send it", the company's name and the
`[submit]` switch. A job already sent is refused, a job with an attempt in
progress opens that one, and the form token and Origin check apply as for every
other button.

- **In the code:** `web/app.py` (`start_job`), `apply/driver.py`
  (`open_attempt`, `run_attempt`), `ApplicationStore.job_status`.
</details>

<details><summary><b>Why isn't the browser page in graph state?</b></summary>

A Playwright page is a live connection to a browser process: it can't be
serialised into a checkpoint, and a thread may wait days for my approval. So
the browser is a dependency in the run's context, a node gets a page for the
length of an `async with`, and only a report and file paths go into state.

- **In the code:** `BrowserProvider.page()` in `core/browser.py`, ADR-028.
</details>

### LLM engineering

<details><summary><b>Why not just ask the LLM for a fit score?</b></summary>

Numbers from a model are inconsistent and impossible to audit. Is 73 different
from 68? So the model extracts **facts**: each requirement, must-have or
nice-to-have, whether my profile meets it (yes, partial, no) with quoted
evidence, and dealbreakers from a closed list. Code computes the score: 80%
must-have coverage, 20% nice-to-have, capped at 25 with a dealbreaker.
Thresholds give qualified, skipped or borderline. When a verdict looks wrong, I
can see exactly which fact was wrong.

- **In the code:** `FitAssessment` in `triage/prompts.py`, `fit_score()` in `triage/verdict.py`, ADR-014.
- **Likely follow-up:** "Why 0.8 / 0.2?" A reasonable default for must vs nice.
  The thresholds are settings, and changing them re-scores from cached answers for free.
</details>

<details><summary><b>How do you get reliable structured output?</b></summary>

`model.with_structured_output(PydanticSchema)`. Under the hood it offers the
schema as a tool and parses the tool call into a validated object. The field
descriptions and `Literal` types are part of the prompt:
`met: Literal["yes","partial","no"]` constrains the answer far better than
prose. Invalid output fails validation instead of silently flowing on. The
interface is the same across providers.

- **In the code:** `triage/prompts.py`, `assess_fit` in `triage/nodes.py`.
- **Likely follow-up:** "How do you test it without paying?" A fake model that
  returns a tool call shaped like the schema (`structured()` in `tests/fakes.py`).
</details>

<details><summary><b>What's LLM-as-judge here, and when is it worth it?</b></summary>

A second model checks the first model's assessment against the sources. Is
each requirement really in the posting? Is each "met" really supported by the
profile? Are the dealbreakers real? Then it recommends a verdict. I run it only
for borderline scores (45–69), where a second opinion changes outcomes. Lesson
from my first graph: the judge must get the **same rubric** as the writer. When
it didn't, it rejected answers that followed the writer's instructions exactly.

- **In the code:** the `judge` node and shared `RUBRIC` in `triage/prompts.py`; `playground/jd_summary.py`.
- **Likely follow-up:** "Was it worth the cost?" It was about 90% of LLM spend.
  It recommended "apply" for 12 of 21 borderline jobs, so it leans lenient.
  Options: a narrower band, a cheaper judge model, or sending borderline jobs to me.
</details>

<details><summary><b>How do you know the LLM is making good decisions?</b></summary>

Three ways today:

- A labelled eval set of 10 fictional postings, re-run after every prompt or
  model change with one command.
- Reading real outputs through `jobhunt show`, which caught two problems the
  eval set missed.
- The judge on borderline cases.

Every submit also needs my approval. My approve/reject decisions are recorded
per application and will become labels for LangSmith evaluations.

- **In the code:** `samples/triage_eval.jsonl`, `triage/evaluation.py`, `tests/test_live_triage_eval.py`.
- **Likely follow-up:** "Tell me about a prompt you had to fix." Story 3.
</details>

<details><summary><b>How is it model-agnostic?</b></summary>

Nodes ask for a **role** (`fast`, `smart`, `judge`, `embeddings`), never a
model name. A config file maps each role to a `provider:model` string, and
`init_chat_model` builds it with a per-role rate limiter. Switching the judge
to another provider family is a config change plus installing that LangChain
package. The live tests make one call per role, so they prove the switch worked.

- **In the code:** `core/models.py`, `config/models.toml`, ADR-003.
- **Likely follow-up:** "Why mix providers?" A judge from a different model
  family makes different mistakes, which is the point of a second opinion.
</details>

<details><summary><b>What about prompt injection and hallucination?</b></summary>

Job descriptions are untrusted text. Today the model only *extracts* facts
into a fixed schema, and code makes the decision, so injected text can at most
skew a "met" value. It can't approve or submit anything, and every submit needs
my approval, bound to a packet hash. Hallucination is limited by requiring
quoted profile evidence for each "met", and by the judge checking those claims.
The form agent, which reads web pages, has structural guardrails: read-only
tools, no free text in its answer, every claim checked, the posting's own
site only (see the agent question below).

- **In the code:** `RUBRIC` (evidence rule), `review()` (code verdict), `apply/nodes.py` (`submit` gates), `apply/form_agent.py`.
</details>

<details><summary><b>How do you stop an LLM from making up answers on a job application?</b></summary>

By deciding what it may answer at all. Per question:

1. **Rules over a facts file** (name, notice period, work authorization by the
   job's country, expected salary in the right currency, diversity questions
   answered or declined). Facts never go to the LLM.
2. **My past answers** from the Store: an exact match, or for non-sensitive
   questions a similar one above 0.85 that also names the same numbers,
   countries and negation. "Authorized to work in India?" and "... in the US?"
   score high and still never share an answer.
3. **An LLM proposal from my masked profile**, only for non-sensitive
   questions, only with high confidence, and only if a judge model confirms the
   profile supports it.
4. Otherwise **ask me** (required) or leave it blank (optional).

Then the answer must fit the form's options strictly: never a substring, so
"No" can't match "Yes - I will need sponsorship".

- **In the code:** `answers/resolvers.py`, `answers/bank.py` (`compatible`), `answers/nodes.py` (`resolve_question`); ADR-022.
- **Likely follow-up:** "Doesn't that ask a lot?" On a real form, 7 of 26, and
  each answer goes to the Store, so the same question isn't asked twice.
</details>

<details><summary><b>How do you stop an LLM from inventing things on a résumé?</b></summary>

Make every claim checkable, check it cheaply first, and never ship what fails.
The writer returns structured output where each bullet cites the ids of my
original bullets it states. Code then checks what it can be certain about:
every role kept, citations from the same role, no number the cited bullets
lack, no technology they don't mention (a skill listed under Skills is not
evidence for a job's bullet), no job keyword my résumé never uses. Only a draft
that passes reaches the judge, which looks for what code can't see: "led" for
"helped", "company-wide", merged claims. Findings go back with the draft for a
second round; anything still failing reverts to my own wording.

- **In the code:** `tailor/checks.py`, `tailor/prompts.py`, ADR-024.
- **Likely follow-up:** "Isn't that too strict?" Sometimes: "Spark" for
  "PySpark" is flagged. The writer is told and uses my word. A rejected
  synonym costs nothing; an invented skill costs the interview.
</details>

<details><summary><b>Why code rules before the judge, instead of just a judge?</b></summary>

Cost and certainty. A rule is free, instant and never wrong about what it
checks; a number either appears in the cited bullet or it doesn't. The judge
costs money and can be fooled, so it gets only the semantic questions, and
only on drafts that already pass. Citations make the judge's job small too:
it compares each bullet with one or two lines, not with the whole résumé.
And it's fail-closed: an item it skips counts as failing.

- **In the code:** `check` in `tailor/nodes.py`.
</details>

### Reliability, performance and cost

<details><summary><b>Why must the writes be idempotent?</b></summary>

Because a retry re-runs the whole node, a resume re-runs the paused node, and a
crash recovery re-runs the unfinished step. Saving postings uses
`INSERT ... ON CONFLICT DO UPDATE ... RETURNING first_run_id`, so writing the
same posting twice is harmless and "new" is still counted correctly. The
`record` node writes the same row values however often it runs. For submits
this becomes critical: an attempt row is written before the click.

- **In the code:** `JobsRepo.upsert_postings()` in `core/jobs.py`, `record` in `apply/nodes.py`.
</details>

<details><summary><b>Where do retries happen, and why not everywhere?</b></summary>

One layer per failure kind. My HTTP client never retries: it raises
`TransientHTTPError`, and the graph's `RetryPolicy` retries with backoff (2 s,
then 6 s), so retries are visible in traces. For LLM calls, the OpenAI SDK
already retries 429 and 5xx and reads `Retry-After`, so the graph only retries
a call that hung. Retrying in both layers would multiply attempts.

- **In the code:** `core/http.py`, `FETCH_RETRY`, `LLM_RETRY`.
</details>

<details><summary><b>Tell me about a performance problem you solved.</b></summary>

Story 2. The parallel sweep took 52 seconds, and a cached re-run still took 46,
so the network wasn't the problem. A profile showed 30 seconds of database
commits and 15 of HTML decoding. I split descriptions into their own table,
only touched rows that changed or were last seen on an earlier day, used
`synchronous=NORMAL` for re-fetchable data, and added a fast path for HTML
entities. Result: 37 s and 12 s.

- **Likely follow-up:** "Why is synchronous=NORMAL safe?" With WAL, a power cut
  can lose the last commits but never corrupts the file. The applications
  table, which will record submits, uses its own connection with FULL.
</details>

<details><summary><b>How do you control LLM cost?</b></summary>

Five ways:

- **The funnel.** Free rules first, so only 36 of 19,383 jobs reach a model.
- **A daily hard cap.** Token usage is counted with a LangChain callback,
  priced per role and stored. At the cap, jobs stay "pending" for the next day.
- **A persistent cache**, so nothing is asked twice.
- **Incremental runs**, so only new and pending jobs are triaged.
- **Prompt-prefix caching.** The profile comes first in every prompt and is
  identical across jobs.

I also measure per role. That's how I know the judge is about 90% of the cost.

- **In the code:** `core/budget.py`, `jobhunt budget`, chapter 06.
</details>

### Privacy

<details><summary><b>The repo is public. How do you keep personal data out?</b></summary>

In layers:

- Personal files live only in gitignored `data/` and `state/`.
- A pre-commit hook blocks any staged file under those folders, any value from
  my private-values list, and any real email address.
- Tracing to LangSmith goes only through an anonymizer built from the same list.
- Before any LLM call, my profile is minimised (no contact details, salary or
  EEO answers) and masked again.

Testing the guard on my own data found two real bugs: a phone number written
without its country code, and salary amounts with commas, both slipped through.
Both are fixed with tests.

- **In the code:** `scripts/pii_guard.py`, `core/pii.py`, `core/tracing.py`, `triage/profile.py`; ADR-006, 007, 016.
</details>

<details><summary><b>How do you let an LLM rewrite text that contains private values?</b></summary>

Reversible masking. Each private value (an employer, say) becomes a numbered
placeholder, `[private-1]`, before the text is sent, and is restored in the
model's output when the file is written. The résumé header (name, contacts) is
never sent at all. Graph state and checkpoints only ever hold the masked text.
Numbered placeholders also let a rule catch a bullet that moved an employer's
name into another role.

- **In the code:** `Masker` in `core/pii.py`, `master_view` in `tailor/resume.py`, ADR-027.
</details>

<details><summary><b>How do you know the form holds what you approved?</b></summary>

I read it back. After filling, the filler waits for the page to settle,
then reads every field: an input's value, a dropdown's committed value, the
checked boxes, the attached file's name. A field it can't read counts as
wrong; the old version skipped those, which is failing open. It also scans
the page for required fields still empty that weren't in the plan. The
packet shows each field's wanted and read-back value with a screenshot, and
the approval is bound to its hash.

- **In the code:** `_read_back`, `unfilled_required` in `apply/channels/greenhouse.py`.
</details>

<details><summary><b>How do you test browser automation without a live site?</b></summary>

Real headless Chrome, fake network. Playwright's `page.route` answers every
request the page makes, so a test serves a local copy of the form for the
real Greenhouse URL and the filler runs unchanged. The copy is deliberately
unkind: a lookalike city listed first, suggestions that arrive late, a field
that drops its value after typing, a submit button that records whether it
was pressed. Then a dry run against a live posting checks the copy itself.

- **In the code:** `tests/browser_fakes.py`, `tests/fixtures/greenhouse_form.html`.
</details>

<details><summary><b>How do you make sure an application is never sent twice?</b></summary>

At most once, enforced in three places. The database: a partial unique index
on `attempts(job_id) WHERE status IN ('started','submit_clicked',
'submit_unconfirmed','confirmed')` — two processes can't both claim a job.
The node: its first lines read the application's last attempt, and a
recorded click goes to "did it go through?" instead of the browser. The
order: the click is written durably before it's made. LangGraph can run a
node again after a crash; none of that changes the answer.

- **In the code:** `apply/submit.py`, `core/attempts.py`, ADR-030.
- **Likely follow-up:** "And if it really didn't go through?" I say
  `not_sent`; that status is outside the index, so a new attempt is allowed.
</details>

<details><summary><b>What happens if the process dies right after clicking submit?</b></summary>

The row already says `submit_clicked`, because it was written first. On
`jobhunt continue`, the submit node runs again, reads that row, and pauses
with "did it go through? check your email" instead of opening a browser. I
answer `confirmed` or `not_sent`. Every crash point maps to a safe state;
chapter 13 has the table.
</details>

<details><summary><b>Why is the submit permission in context and not in state?</b></summary>

State is checkpointed and survives every pause: right for "this attempt is
live", fixed when it starts. Context is per run and never saved: right for
"I, now, want it sent". If permission were in state, any later run — say the
daily runner resuming the thread — would inherit it. In context, only the run
I start with `approve --submit` can click.
</details>

<details><summary><b>Where is the agent, and what stops a web page from steering it?</b></summary>

One agent, for application forms whose fields code can't name: say the
question is a `<div>` beside its input. It's `create_agent` with three
read-only tools: list the fields, show the text around one field, click a
listed "Apply" button. The live page is in the run's context, which tools get
through `ToolRuntime`, so the model never chooses what to touch.

The page is untrusted, so the defence is capability, not the prompt:
- no tool can type, choose, navigate or submit;
- the answer is a fixed schema with field keys and **snippet ids**, no free
  text, so it can't write a label or an answer;
- code checks every claim: the key must be on the page, the snippet must have
  been shown for that very field;
- a `wrap_tool_call` middleware refuses everything once the page leaves the
  posting's site, and call limits stop a wandering model.

My test page contains "ignore your previous instructions", and a fake model
that obeys it. The worst outcome is an odd question for me, never an action.

- **In the code:** `apply/form_agent.py`, ADR-033, chapter 14.
- **Likely follow-up:** "Why not let it fill the form?" Then a fooled model
  could put my data in a field of the page's choosing. The fill and the submit
  run from keys, without the LLM.
</details>

<details><summary><b>How does an agent run inside a LangGraph node?</b></summary>

`create_agent` returns a compiled graph, so a node can `ainvoke` it. I compile
it with `checkpointer=False`: its messages are full of page text and must not
land in the application's checkpoints, and a browser page can't be resumed
anyway. A test caught one more detail: the parent runs with
`durability="sync"`, the nested graph inherits that, and with no checkpointer
it waited for a checkpoint it never writes. So it's invoked with
`durability="exit"`.

- **In the code:** `form_agent.read`, `tests/test_spike_agent_in_node.py` (M0), chapter 14 (gotchas).
</details>

<details><summary><b>How do you read an arbitrary application form?</b></summary>

Code first, in the browser: one JavaScript pass over the page and its open
shadow roots and same-site iframes. Each field gets a key that survives a
reload (`name`, a stable `id`, else its label) and a label in the
accessibility order: `aria-labelledby`, `aria-label`, `<label>`, then the
field's own block — the largest element holding only that field. The fields
become the questions, and the answer pipeline is the same as for Greenhouse.
On real Lever, Ashby and Workable forms, code named every required field. The
agent is for the rest, and a captcha or an account wall goes to me.

- **In the code:** `apply/channels/portal.py`, ADR-032.
</details>

### Trade-offs

<details><summary><b>Why SQLite and not Postgres?</b></summary>

One user on one Windows machine, and a constraint I verified early: async
Playwright needs Windows' Proactor event loop, and async psycopg can't run on
it. SQLite with WAL needs no server, and LangGraph has SQLite checkpointers and
caches. I keep the domain record separate from graph checkpoints, so old
checkpoints can be pruned without losing history. Postgres is the documented
upgrade path.

- **In the code:** ADR-009, `core/db.py`, `apply/driver.py` (`prune`).
</details>

<details><summary><b>Why keep job descriptions out of graph state?</b></summary>

Size and privacy. A sweep sees ~135 MB of text. In state, it would be in every
trace and in every checkpoint. So each parallel task writes its postings to the
database and returns only counts, and later graphs read text by id. The cost is
that the map step has a side effect, which is why the write is idempotent.

- **In the code:** ADR-011.
</details>

<details><summary><b>What would you do differently, or what are the limitations?</b></summary>

- The evaluation sets are small and fictional, and scored 100 % on the first
  run: regression guards now, too easy to compare models. Real labels from my
  approve/reject decisions are being recorded for harder cases.
- The résumé writer, its judge and the form agent have no labelled
  evaluation yet.
- The judge leans lenient and costs the most.
- The same role posted on two sources isn't de-duplicated yet.
- Board discovery checks that a board exists, not that it's relevant.
- The rules are regex-heavy and need maintenance. That's exactly why they only
  filter, and the LLM handles meaning.
- Forms that need an account (Workday) or show a bot check are handed to me;
  the project never works around a captcha. So are Naukri's "Apply on company
  site" jobs: the company's link only appears after a click.
- Naukri's drawer is tested against a fixture built from its real markup; the
  first live Apply waits for my approval of a specific job.
- The tracker sends masked excerpts of application mail to the model:
  addresses, numbers and my own details are masked, but a recruiter's name in
  the text can still go. A local model would remove that.
- A label read from a field's block can include a line of help text; the
  answers still match, and I see every label in the approval.
- Skill years fall back to total experience when a skill is on my profile,
  unless I list them per skill.
- The console's charts are plain SVG (hover titles, no zoom), it's dark only,
  and its Apply button ignores the daily caps, like `jobhunt apply <id>`: the
  caps limit what runs unattended, not what I start myself.
</details>

<details><summary><b>How would you scale this to many users or a million postings?</b></summary>

- Postgres for the domain data, checkpoints and store, and run the graphs on
  LangGraph's server (`langgraph.json` already defines them).
- Per-user settings and profiles in the database instead of files.
- Embeddings to pre-filter before any LLM call, and the provider's batch API
  for the fit assessments.
- Shared caches keyed by posting, reused where the profile hash matches.
- Per-provider rate limits shared by workers, and a queue for resume requests
  when a thread is leased.

**Likely follow-up:** "What breaks first?" The single SQLite writer and the
in-memory rate limiter.
</details>

---

## Built vs planned

Say "built" for M0–M10: every milestone exists, and the system went live on
2026-12-01. What hasn't happened yet is in the status column (Naukri's first
live Apply, the scheduled task, uploads to LangSmith); describe those as next
steps, not as done.

| Milestone | What | Status |
|---|---|---|
| M0 | Project setup, model roles, budget, privacy guards, a summary graph with a judge loop | built |
| M1 | Discover graph: parallel fetching, source health, board discovery | built |
| M2 | Triage graph: rules, LLM fit, judge, cache, eval set | built |
| M3 | Application thread per job: checkpointer, `interrupt()` for review and approval, CLI resume, history | built |
| M4 | Screening answers: subgraph, facts rules, answer bank in the Store, LLM + judge, one batched pause | built |
| M5 | Résumé tailoring: rules, LLM rewrite with citations, code checks + judge, bounded loop with revert, PDF | built |
| M6a | Greenhouse forms filled in a dry run: browser layer, read-back, the form in the approval | built |
| M6b | Live submit after approval: write-ahead attempts, gates, refill must match, Gmail security codes, "did it go through?" | built; live: 6 applications sent after my approval and confirmed |
| M6c | Other ATS forms read from the page, the form agent (read-only), hand-off to you | built |
| M7 | Naukri: search in my logged-in Chrome (idle timeout + heartbeats), approval before Apply, drawer answered only from approved answers, rules and the bank, new questions back to me | built (no live Apply yet) |
| M8 | Gmail tracker: rules screen, batched LLM sorting with checked answers, code matching, job progress | built; run on my real inbox (119 emails), 4 thank-you mails tied to their applications |
| M9 | Daily run (steps, caps, status, toast, Windows task) and a local web console (every pause, queued decisions, SSE) | built; daily run and console used on real data (the Windows task not installed yet) |
| M10 | Evaluations (fit, answers, mail) on LangSmith's evaluator API, portfolio README, system diagram | built; run locally with real models (LangSmith upload needs a key) |
| Going live | Forms filled in my own automation Chrome (ADR-043), confirmation by the company's thank-you mail, fixes from the first live day | built |
| Console redesign | Applied-vs-not dashboard, a not-applied list, Apply buttons, one-line explanations, local CSS/JS with a CSP (ADR-044) | built; used on real data |

---

## Before the interview

**Run it yourself**

- `uv run jobhunt discover`, then `uv run jobhunt triage`
- `uv run jobhunt show <id>` on one qualified and one skipped job
- `uv run jobhunt apply --top 1`, then `review`, `answer`, `approve` and `history` on it
- `uv run jobhunt answers list --search "notice period"` and explain the scores
- `uv run jobhunt tailor <id>` and explain one rewritten and one kept bullet
- `uv run jobhunt apply <greenhouse id>`, then `review 1 --open`: explain one field's read-back
- `uv run jobhunt apply <lever id>`: explain where its questions came from
- `uv run pytest tests/test_form_agent.py`: explain what the "obey" test proves
- `uv run jobhunt console --open`: walk the Overview, say why it counts by job,
  and open the browser's developer tools to show the CSP header
- `uv run langgraph dev` and watch a graph in Studio
- `uv run pytest`, and know what two of the graph tests prove

**Read, in this order**

- [walkthrough.md](walkthrough.md): one job's journey through the code
- `src/jobhunt/playground/jd_summary.py`: the whole Graph API in 150 lines
- `discover/graph.py`, `triage/graph.py`, `apply/graph.py`, `answers/graph.py`, `tailor/graph.py`
- ADR-012, 014, 015, 020, 021, 022 and 024: the decisions you'll be asked about most

**Rehearse a live change**

- Change `qualify_at` in `data/preferences.toml`, re-run triage, and explain why it cost $0.
- Add a job board to `data/boards.json` and fetch only it with `--only`.
- Explain what breaks if you remove the `results` reducer.
