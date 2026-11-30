# ADR-036: Naukri: your approval before the Apply click, a drawer answered only from what you approved or confirmed

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M7

## Context
On Naukri the questions are not known before applying. Clicking **Apply**
either applies at once (no questions) or opens a chat drawer that asks the
recruiter's questions one by one, each sent with **Save**; the last Save
applies. The M7 live read (read-only) found no questions and no company-site
link in the job page's data. The old pipeline clicked Apply with no approval,
answered from a JSON file, skipped what it could not answer, and could read
the question it had just answered (a stale-read race).

The plan (safety rules) fixed the shape: approval before the Apply click; after
it, drawer questions may only use bank or rule answers; anything else ->
abandon before Save, ask you, requeue; drawer abandonment checked before any
live run.

**The abandonment check (M7, read-only):** the old system closed 14 drawers
before their last Save. Of those still open, 9 of 9 still offer "Apply" on
their job page; the 3 jobs it applied to show "Applied" and no Apply button.
So closing the drawer sends nothing, and the job page says so.

## Options considered
1. **Click Apply to read the questions, then ask for approval.** The click may itself apply.
2. **Approve first; answer anything with an LLM in the drawer.** You would not have seen those answers.
3. **Approve first; the drawer may use only what you approved, rules over your facts and your saved answers; any other question closes the drawer before its Save and comes back to you.**

## Decision
Option 3.
- `read_form` (channel `naukri`) opens the job page in your Chrome and reads
  what it offers (`job_page`): **Apply** -> a reading with the questions met
  in earlier tries of this thread (none at first); **Apply on company site**
  -> hand-off (ADR-034) without clicking (the company's link appears only
  after a click); **Applied** -> hand-off (so you can record it); **expired**
  (redirected to a search page) -> the thread ends `posting_closed`; a login
  page or bot check stops the run (`jobhunt continue` after you deal with it).
- `fill_form` makes the form `ready` (nothing to fill before the click); the
  packet says what Approve will do. Dry-run threads never click Apply.
- `submit` (live, your `--submit`, all M6b gates; not the Gmail one: Naukri
  emails no codes): re-read the page (must offer Apply), **record the click,
  click Apply**, then `run_drawer`. Each question is answered by
  `_drawer_answerer`: your approved answer to that very question, else
  `rules_then_bank` (rules over `data/facts.toml`, then your saved answers);
  never an LLM. An optional question nothing answers is skipped. After a Save,
  the next question is the first NEW recruiter message (the stale-read fix).
- Anything else (a question nothing may answer, an answer that did not land,
  too many questions) -> the drawer is **closed before its Save**, the job page
  is read again, and only if it offers **Apply** again is the attempt
  `withdrawn` (`submit_clicked -> not_sent`, with that evidence): the one
  automatic "not sent" after a recorded click. An unanswered question goes
  into the reading and the thread routes to **`answers_again`**: the same
  answers subgraph as a second node (rules, bank, a checked LLM proposal, or
  you), then `fill_form -> prepare -> approve`: a new packet for you.
- Applied ("Applied to ..." or the page's Applied badge) -> `confirmed`.
  Anything unclear after the click -> `submit_unconfirmed` -> "did it go
  through?" (ADR-030).

## Consequences
- Nothing reaches Naukri that you did not approve or confirm as a fact or a
  saved answer; every drawer answer and its source are in the outcome.
- A job with a new question costs you one more approval; that answer is saved,
  so the next job with the same question goes through.
- "Apply on company site" jobs are yours to apply to (with the tailored résumé).
- Naukri sends the résumé on your Naukri profile unless the drawer asks for a
  file; then the tailored PDF you approved is uploaded.
- The drawer's live behaviour (answering, Save) is tested against a fixture
  built from Naukri's own markup; the first real Apply waits for your approval
  of a specific job.

## Links
- `src/jobhunt/apply/channels/naukri.py`, `src/jobhunt/apply/submit.py` (`_apply_on_naukri`, `_drawer_answerer`), `src/jobhunt/apply/nodes.py` (`_read_naukri`), `src/jobhunt/core/attempts.py` (`withdrawn`)
- `tests/test_naukri_flow.py`, `tests/fixtures/naukri_job.html`
- ADR-030 (attempts), ADR-034 (hand-off), ADR-035
