# 13 — Side effects: sending an application at most once

## The problem

Everything before this milestone could be repeated: fetching boards, scoring
jobs, tailoring, even filling a form in a dry run. Submitting cannot. An
application sent twice looks careless; an application that *might* have been
sent must not be sent again blindly; and all of this has to hold when:

- the process dies at any line — before, during or after the click;
- the site never shows its "thank you" page, or asks for a code it emailed;
- a run is resumed days later, by you or by a scheduled job;
- the form has changed since you approved it.

The goal is **at most once**, with every unknown handed to you — never "retry
and hope".

Official docs: [Durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution)
(nodes may run again; make side effects safe to repeat),
[Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts).

```mermaid
stateDiagram-v2
    [*] --> started: claim (gates passed)
    started --> not_sent: refused before the click
    started --> submit_clicked: recorded BEFORE the click
    submit_clicked --> confirmed: "thank you" seen
    submit_clicked --> submit_unconfirmed: no confirmation / any error
    submit_unconfirmed --> confirmed: you — "it went through"
    submit_unconfirmed --> not_sent: you — "it did not"
    not_sent --> [*]: the job may be tried again
    confirmed --> [*]: never applied to again
```

## The concepts

### 1. A node can run more than once

LangGraph saves a checkpoint after each step. If the process dies after a
node did its work but before that checkpoint is written, the node runs
**again** on resume (`jobhunt continue`). For a dry run that is fine. For a
submit it would be a second application. So the checkpoint cannot be the
record of the side effect; something that is written *before* the side
effect must be.

### 2. The domain record is the truth; the node reads it first

The `attempts` table (migration 5) holds one row per live submit attempt,
on a connection with SQLite's `synchronous=FULL` (a committed row survives a
power cut). The `submit` node's **first lines** read this application's last
attempt ([apply/submit.py](../../src/jobhunt/apply/submit.py)):

| Last attempt | What the node does |
|---|---|
| `submit_clicked` / `submit_unconfirmed` | **never clicks**: goes to "did it go through?" |
| `confirmed` | reports it submitted; nothing else |
| `started` | the run that wrote it died before any click: closed as `not_sent` |
| none / `not_sent` | carries on to the gates |

This is what makes the node safe to run again, whatever brought it back.

### 3. Write ahead: record the click, then make it

```python
await asyncio.to_thread(attempts.mark_clicked, aid)   # durable first
await button.click()                                    # then the side effect
```

Every crash point lands somewhere safe:

| The process dies... | The row says | Next run |
|---|---|---|
| before the claim | nothing | normal |
| after the claim, before the click | `started` | closed as `not_sent`, tried again |
| between marking and clicking | `submit_clicked` | you are asked (it was not sent: you say so) |
| after the click | `submit_clicked` | you are asked (check your email) |
| after `finish()` | `confirmed` / `submit_unconfirmed` | reported / you are asked |

The other order — click, then record — has a window where an application
went out and nothing remembers it.

### 4. Let the database refuse

"Only one attempt per job" is a **partial unique index**, not an `if`:

```sql
CREATE UNIQUE INDEX attempts_one_blocking ON attempts(job_id)
    WHERE status IN ('started', 'submit_clicked', 'submit_unconfirmed', 'confirmed');
```

Two processes racing to claim the same job cannot both win: SQLite rejects
the second insert. `not_sent` is outside the index, so a refused or
never-clicked try can be retried; `confirmed` is inside, so a job is never
applied to twice. The same posting under another id is caught by company +
title (`already_applied`).

### 5. Gates, all before anything is claimed

In order, each one free and side-effect-free: the approval is for this exact
packet; the thread is live **and** this run carries your permission; the
`[submit] enabled` switch; the approved form read back cleanly; the résumé
file still has the approved hash; at most `max_open_blockers` unresolved
attempts; not already applied elsewhere; Gmail readable. A refused submit
leaves no attempt row behind.

### 6. Permission belongs to the run, not the thread

Two facts decide whether a submit may happen, and they live in different
places on purpose:

| Fact | Where | Why |
|---|---|---|
| "this attempt is live" | **state** (`mode`), fixed at `apply --live` | must survive days of pauses unchanged |
| "you, now, want it sent" | **context** (`allow_submit`), only from `approve --submit` / `continue --submit` | must **not** survive: a later run (the daily runner) never inherits it |

Context is not checkpointed (chapter 06) — usually a limitation, here the
point.

### 7. Verify again just before acting

A browser page cannot survive the approval pause, so `submit` fills the form
again in one node and compares the fresh read-back with the one you approved
(`compare_readback`). Any difference — a new required field, a value that no
longer sticks — and nothing is clicked: the attempt ends `not_sent` and the
graph goes back to `fill_form` → `prepare` → **your approval again**. The
approval covers the whole form, every time.

### 8. The unknown goes to a person

No confirmation within the timeout, or any error after the click, ends as
`submit_unconfirmed`, and the thread pauses at `check_sent`: "did it go
through?" `jobhunt sent <#> confirmed|not_sent` records your answer in the
attempt row. Nothing ever retries a clicked submit on its own.

### 9. Codes from your mailbox

Some Greenhouse boards answer a submit with "enter the 8-character code we
emailed you". `core/gmail.py` reads it ([ADR-031](../decisions/ADR-031-gmail-security-codes.md)):
only mail since the click, only a code within 80 characters after "security
code", only from a mail naming the company, never a code already used. Gmail
errors propagate: an expired token must not look like "no mail yet" — which
is also why Gmail health is a gate *before* the click.

### 10. When the first click may already be the side effect (M7)

On Naukri, **Apply** applies at once for a job with no questions; otherwise
it opens a drawer whose **last** Save applies. You cannot know which before
clicking, so the click is treated like a submit click: recorded first
(`mark_clicked`), then made ([ADR-036](../decisions/ADR-036-naukri-apply-after-approval.md)).

Inside the drawer, every question is answered from what you approved, rules
over your facts or your saved answers, and nothing else. Anything else closes
the drawer **before** its Save. Is that "not sent"? Rule 8 says only you may
turn a recorded click into "not sent" — unless there is evidence as good as
your word. Here there is:

- **checked before any live run**: of the 14 drawers the old system closed,
  the 9 postings still open all offer "Apply" again; the 3 it applied to show
  "Applied";
- **checked every time**: after closing the drawer, the job page is read
  again, and only if it offers **Apply** does `attempts.withdrawn()` record
  `submit_clicked -> not_sent`, with that evidence in the row. Anything else
  stays `submit_unconfirmed` and goes to you.

`withdrawn()` is the one automatic "not sent" after a click, and it refuses
without evidence or from any status but `submit_clicked`.

## What testing found

The first end-to-end submit test never saw a "thank you": the fixture's
stand-in for react-select left its hidden *required* input in place after a
value was chosen, so Chrome's own form validation blocked the submit event.
Real react-select renders that input only while the select is empty. The
protocol handled it exactly as designed — clicked, no confirmation, so
`submit_unconfirmed` and a question to you — which is the point of failing
closed: a wrong assumption shows up as a question, not as a duplicate.

## In this repo

| File | What to look at |
|---|---|
| [apply/submit.py](../../src/jobhunt/apply/submit.py) | `submit` (first lines, gates, claim), `_fill_and_click` (refill, compare, mark, click, code, finish), `check_sent`, `route_after_submit` |
| [core/attempts.py](../../src/jobhunt/core/attempts.py) | `AttemptStore`: `claim`, `mark_clicked`, `finish` (guarded transitions), `resolve`, `expire_stale`, `already_applied` |
| [core/db.py](../../src/jobhunt/core/db.py) | migration 5: `attempts`, the partial unique index, `otp_codes` |
| [core/gmail.py](../../src/jobhunt/core/gmail.py) | `GmailReader.health`, `security_code`; `otp_from_message` |
| [apply/channels/greenhouse.py](../../src/jobhunt/apply/channels/greenhouse.py) | `submit_button`, `confirmation`, `wait_outcome`, `enter_code` |
| [apply/driver.py](../../src/jobhunt/apply/driver.py) | `decide(..., allow_submit)`, `continue_(..., allow_submit)`, `answer_sent` |
| [tests/test_attempts.py](../../tests/test_attempts.py) | the state machine, the index, codes, comparison |
| [tests/test_submit_flow.py](../../tests/test_submit_flow.py) | confirmed, no permission, switch off, code, unconfirmed, a recorded click never repeated, a changed form, the gates |
| [apply/submit.py](../../src/jobhunt/apply/submit.py) | `_apply_on_naukri` (re-read, mark, Apply, drawer, evidence), `_drawer_answerer` (M7) |
| [core/attempts.py](../../src/jobhunt/core/attempts.py) | `withdrawn`: the one automatic "not sent" after a click, with the page's evidence (M7) |
| [tests/test_naukri_flow.py](../../tests/test_naukri_flow.py) | one-click, a drawer answered by rules, a question that comes back to you, an answer that did not land (M7) |

## Gotchas we hit

- **"No confirmation seen" on every live submit, though all went through.**
  After an emailed code, Greenhouse's button was still spinning when the 20 s
  page wait ended; Workable's read "Submitting…". The ATS's own "Thank you for
  applying to <company>" mail came 20-80 s after the click. Now: 60 s after a
  code, 45 s otherwise, then the receipt mail (after the click, naming the
  company) confirms it; only then are you asked. Not when the code never
  arrived: that run cannot have finished the form, so a receipt would be for
  an application finished elsewhere (the first live submit, finished by hand).

- **The first live code was turned away.** Greenhouse's mail "Security code
  for your application to Capco" names the company only in its SUBJECT; the
  body says "Copy and paste this code into the security code field on your
  application: …". The reader checked the company against the body alone, so
  the right code never qualified, and the submit waited out its 8 minutes
  while you finished the application by hand. The company is now checked
  against subject + body (the code itself is still read from the body only),
  "verification code" counts too, and a test uses Greenhouse's real wording.
  Tests that fake the whole reader (`FakeGmail`) could not have caught it: the
  new test fakes only the Gmail API underneath the real reader.

- **A fixture that blocked its own submit** (above).
- **A test that could reach real services.** An early `submit` fetched
  services before noticing there was no applications row; a bare test call
  would have fallen back to the project's real configuration. The node now
  refuses before touching services.
- **Stale outcomes in a loop.** After "the form changed" sends you back to
  approve, the old outcome must not survive a rejection: `approve` resets
  `outcome` to `None` on every decision.
- **Two connections, one write lock.** A test wrote on one SQLite
  connection inside an open transaction while another tried to write:
  "database is locked". Commit per statement when connections interleave.
- **Rich markup ate settings names.** `"[gmail] token_path"` printed as
  `token_path`: square brackets are markup in Rich; escape them.

## Try it

```powershell
uv run jobhunt doctor                               # live submit switch, Gmail, unresolved submits
uv run jobhunt apply <greenhouse job id> --live     # a live attempt (still pauses for you)
uv run jobhunt review 1 --open                      # LIVE banner, résumé, answers, form read-back
uv run jobhunt approve 1 --submit                   # type the company name: it is sent
uv run jobhunt attempts                             # the attempts table
uv run jobhunt sent 1 confirmed                     # answer "did it go through?"
uv run pytest tests/test_submit_flow.py             # the protocol against the local form
```

Before a real submit: `[submit] enabled = true` and `[gmail] token_path` in
`data/preferences.toml`, and the old pipeline's scheduled task switched off.

Naukri (M7) uses the same commands: `jobhunt apply <naukri job id> --live`,
`jobhunt approve <#> --submit`; after the submit, the drawer's questions and
where each answer came from are printed. Gmail is not required for Naukri.

Experiments:
1. Swap the two lines in `_fill_and_click` (click first, then
   `mark_clicked`) and raise an exception between them in a test. What does
   the next run do, and what would it have done in the right order?
2. Drop `'confirmed'` from the partial unique index in a scratch database.
   Which test fails, and what real-world mistake would it have allowed?
3. Put `allow_submit` in state instead of context. Which scenario would now
   submit without you?
