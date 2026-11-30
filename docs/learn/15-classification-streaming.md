# 15 — Classifying many items with an LLM, and streaming a run

## The problem

Applications are sent (M6b, M7). What happens next arrives by email: "we have
received your application", "we'd like to schedule an interview", "unfortunately
...". The pipeline should notice those, tie each to the right application, and
show where every job stands, without you reading your inbox for it.

That is a classification job over many items, with three constraints:

- **Most mail is not about an application.** Newsletters, receipts, friends:
  sending all of it to a model costs money and sends private mail away.
- **The model may sort, but must not decide what changes.** "Which of my 40
  applications is this about?" changes your record; a model's guess is not
  good enough.
- **A run should be watchable.** Dozens of emails, several LLM calls in
  parallel: you want to see each result as it lands, not one summary at the end.

## The concepts

### 1. Rules first: most mail never reaches a model

`screen()` ([tracker/rules.py](../../src/jobhunt/tracker/rules.py)) decides from
the **sender, subject and Gmail's snippet** only, the metadata
`GmailReader.meta()` reads without downloading the body:

1. a subject that is never about an application (security codes, job alerts,
   newsletters) → ignored;
2. a sender on an ATS or job site (`greenhouse-mail.io`, `lever.co`, `naukri.com`,
   ...) → read further;
3. a sender, subject or snippet that names a company you applied to → read further;
4. job words ("application", "interview", "offer", ...) → read further;
5. anything else → ignored, its body never downloaded.

Same idea as triage's funnel (chapter 05): free, exact rules take most of the
volume, the LLM gets only what rules cannot read.

### 2. Three ways to classify many items

| | How | Good | Watch out |
|---|---|---|---|
| **One call per item, in parallel** | `Send("classify", item)` per item (chapter 03) | per-item retry, error handler and trace; simplest prompt | one system prompt and round trip per item: the most tokens |
| **`model.abatch(inputs)`** | LangChain runs many independent calls concurrently inside ONE node (`config={"max_concurrency": n}`) | little code | one node: one failure policy for all; less visible in the graph |
| **Several items per call** | one prompt lists N items; the structured output lists N answers | the system prompt and instructions paid once per N items | an item left out; **cross-talk** (one item's facts written on another) |

Provider **batch APIs** (submit a file, results within hours, about half the
price) suit offline bulk work, not a run you are watching.

This repo combines the first and third: `screen` cuts the pending mail into
batches of `batch_size` (6), and `route_classify` sends one `Send` per
**batch**. Each `classify` task makes one structured call
(`with_structured_output(MailBatch)`), and up to `max_concurrency` batches run
at the same time.

### 3. Checking a batch answer before using it

A batch answer is checked item by item (`prompts.check`):

- every asked id answered **exactly once** (no gaps, no duplicates);
- each answer carries a **quote copied from THAT email**, found in that email's
  own text. Cross-talk fails here: a quote from email 1 is not in email 2;
- a company or job title the email does not contain is **blanked**: the
  model's reading of the email is a fact to check, never trusted as is.

An answer that fails is **asked again alone**, once (no neighbour to confuse it
with); still wrong → `unclassified`, never used. The tests make a fake model
leave an email out, invent a quote and swap two answers, and check that all
three end up right after the single re-ask.

### 4. Code decides what changes data

The model says what kind of mail it is and what company and role it names.
`match()` decides which application it is about: a company the mail itself
names is the only key; only applications started before the mail; sent ones
first; one company → that one; several at one company → the clearly best
title; anything less certain → left for you (`jobhunt mail link`). A job's
stage then moves **forward only** (applied → confirmation → assessment →
interview → offer), and a rejection ends it (`MailStore.advance`).

### 5. Streaming a run

`astream(..., stream_mode=...)` emits while the graph runs:

| mode | emits | used here |
|---|---|---|
| `values` | the whole state after each step | — |
| `updates` | each node's update, as it finishes | each `classify` batch's results |
| `custom` | whatever a node sends through `runtime.stream_writer(...)` | "read 12 new messages", "4 not about an application" |
| `messages` | LLM tokens as they are generated | — (structured output: nothing to read until it is whole) |
| `debug` / `tasks` | task start/finish events | — |

Ask for several and each item is a `(mode, chunk)` pair. A spike pinned one
detail the CLI relies on: **updates of parallel `Send` tasks arrive as each
task finishes**, not when the whole super-step ends (tasks of 0.2 s, 0.8 s and
1.5 s streamed at 0.2, 0.8 and 1.5 s; the node after them at 1.5 s). So
`jobhunt track` prints each batch's results the moment that batch is done.
Docs: [Streaming](https://docs.langchain.com/oss/python/langgraph/streaming).

### 6. Mail is private: read little, send less, keep almost nothing

[ADR-038](../decisions/ADR-038-mail-privacy.md): metadata first (ignored mail
is never downloaded); only job-related bodies reach the model, trimmed to
`excerpt_chars`, with your private values, **every** e-mail address and phone
numbers masked; the model sees short ids (`e1`), not Gmail's; bodies are never
stored and never enter graph state (the classify task reads them itself, like
discover's postings in ADR-011): the database keeps the sender, subject,
snippet and one short quote.

## In this repo

| File | What to look at |
|---|---|
| [tracker/graph.py](../../src/jobhunt/tracker/graph.py) | the wiring; `LLM_RETRY`, `error_handler=classify_failed` |
| [tracker/nodes.py](../../src/jobhunt/tracker/nodes.py) | `fetch_mail` (cursor, oldest first), `screen`, `route_classify` (Send per batch), `classify` (check, re-ask alone, budget), `match`, `finish` |
| [tracker/prompts.py](../../src/jobhunt/tracker/prompts.py) | `MailBatch`, `SYSTEM`, `excerpt` (masking), `check` |
| [tracker/rules.py](../../src/jobhunt/tracker/rules.py) | `screen`, `company_keys`, `same_company`, `match`, `STAGE` |
| [core/mail_store.py](../../src/jobhunt/core/mail_store.py) | `mail`, `mail_runs`, `job_progress`; `advance` (forward only) |
| [core/gmail.py](../../src/jobhunt/core/gmail.py) | `list_since`, `meta` (no body), `body`; one client per worker thread |
| [cli.py](../../src/jobhunt/cli.py) | `track` (two stream modes), `mail list`, `mail link`, `progress` |
| [tests/test_tracker.py](../../tests/test_tracker.py) | the run end to end; masking; batches; bad batch answers; budget; rules |

## Gotchas we hit

- **A domain is not a company.** The first matcher fell back to the sender's
  domain when the company a mail named matched nothing, so a rejection from
  "Gamma Corp" (sent from a shared domain) matched "Example Labs". Now a
  company the mail names is the only key; the sender's name and domain are
  used only when the mail names none, and ATS and mailbox domains never count.
- **Legal suffixes hide generic names.** Stripped of "Corp" and "Labs", "Data
  Corp" and "Data Labs" are both "data". Names that are equal only in generic
  words no longer match.
- **Google's API client is not thread-safe**, and bodies are read from several
  worker threads at once (`asyncio.to_thread`): one client per thread
  (`threading.local`).
- **Gmail's `after:` has 1-second steps** and lists newest first. The tracker
  reads the oldest first (a capped run is continued by the next), starts the
  next run one minute before the newest mail it read, and skips ids it knows.
- **Budget mid-batch:** answers already checked are kept; mail not yet sorted
  stays `pending` for the next run, rather than becoming "unclassified".

## Try it

```powershell
uv run jobhunt track --days 14 --no-llm     # read and screen only: what would be sorted?
uv run jobhunt mail list --all              # ignored, waiting, sorted
uv run jobhunt track                        # sort and match (needs [gmail] token_path)
uv run jobhunt mail list --unmatched        # what it could not tie to a job
uv run jobhunt mail link <mail id> <job id> # tie it yourself
uv run jobhunt progress                     # where each job stands
uv run pytest tests/test_tracker.py -v
```

Experiments:
1. In `classify`, comment out the loop that asks a failed answer again alone,
   and run `test_a_bad_batch_answer_is_asked_again_alone`. Why does
   `"crosstalk"` leave two emails unsorted where `"drop"` leaves one?
2. Set `batch_size = 1` in a test and count the model's prompts. Then 20. What
   would you trade between cost and the chance of cross-talk?
3. In `rules.company_keys`, remove the early `return [stated]` (so the sender's
   name and domain are tried too) and run `test_a_run_sorts_matches_and_moves_jobs_on`.
   Which mail is now tied to which job, and why is that wrong?
