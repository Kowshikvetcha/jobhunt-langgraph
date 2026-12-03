---
type: module
tags: [jobhunt/module, jobhunt/apply, jobhunt/safety]
source: src/jobhunt/apply/submit.py
milestone: M6b
aliases: [apply/submit.py, jobhunt.apply.submit, submit node, check_sent, SentAnswer, compare_readback]
---

# apply-submit

> **The only code that can send an application: the `submit` node with its at-most-once protocol, the Naukri Apply-and-drawer path, and the `check_sent` pause.**

## Purpose

Everything that could send happens in **one** node, because a browser page cannot survive a checkpoint and an emailed security code can take minutes to arrive. The node is written so that running it again (a crash, `jobhunt continue`) is always safe: the domain record in [[table-attempts]], not the checkpoint, is the truth about whether a click happened.

## Where it sits

- Node `submit` after `approve` in the [[apply-graph]]; routes to `check_sent`, `fill_form`, `answers_again` or `record`.
- Uses [[core-attempts]] (claim / mark_clicked / finish / withdrawn), [[core-gmail]] (health, security codes, receipts), [[core-browser]] (page, snapshot), [[pkg-apply-channels]] (`target`, `fill_form`, `submit_button`, `wait_outcome`, `enter_code`), [[apply-channels-naukri]] (drawer), [[apply-form]] (`form_plan`), [[answers-nodes]] (`rules_then_bank`, `_profile_text`) and [[answers-resolvers]] (`match_option`, `norm_label`).
- Permission comes from [[core-context]]: `AppContext.allow_submit`, set only by `approve --submit` / `continue --submit` via [[apply-driver]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `SentAnswer` | pydantic model | `sent: "confirmed" \| "not_sent"`, `note` — the `check_sent` resume schema |
| `compare_readback(approved, fresh)` | function | differences between the approved read-back and a fresh refill (problems, fields gone, values changed) |
| `_out(status, reason, **extra)` | helper | builds `outcome` + event; `submitted` is True for `submitted`, None for `unconfirmed`, else False |
| `submit` | node (async) | gates, claim, then `_fill_and_click` or `_apply_on_naukri` |
| `_fill_and_click` | helper | refill, compare, find the button, **record the click**, click, wait for confirmation / code / receipt, `finish` |
| `NOT_APPLY` | const | why a Naukri page no longer offers Apply |
| `_drawer_answerer` | helper | the only sources allowed to answer a Naukri drawer question |
| `_with_question` | helper | adds a drawer question to `reading["questions"]` (id `naukri:<sha1>`) |
| `_apply_on_naukri` | helper | reread → record click → Apply → `run_drawer` → classify the end |
| `_wait_for_code` | helper | polls Gmail for a security code until `otp_timeout_seconds` |
| `_wait_for_receipt` | helper | polls Gmail for the ATS's "thank you for applying" mail until `receipt_timeout_seconds` |
| `route_after_submit` | router | `unconfirmed` → `check_sent`; `changed` → `fill_form`; `new_questions` → `answers_again`; else `record` |
| `check_sent` | node, **interrupt** | payload `kind: "check_sent"` (attempt id, detail, screenshot); returns `SentAnswer` |

## The at-most-once protocol, step by step

1. **Gate 1, approval binding** — `approval.packet_hash` must equal the current `packet_hash`, else `refused`.
2. **Gate 2, live thread and live run** — `state["mode"] == "live"` **and** `context.mode == "live"`, else `approved_dry_run` (nothing submitted). No applications row or no attempts store → `refused` (before any service is touched further).
3. **Read the last attempt first** (`attempts.latest_for_application`): `submit_clicked` / `submit_unconfirmed` → `unconfirmed` ("never clicked twice", straight to `check_sent`); `confirmed` → `submitted`; `started` (a run that died before clicking) → closed as `not_sent`.
4. **Gate 3, permission for this run** — `context.allow_submit`, else `not_submitted`.
5. **Gate 4, master switch** — `[submit] enabled`, else `submit_disabled`.
6. **Gate 5, clean approved form** — form status `filled` (Naukri: `ready`) and the résumé file's SHA-256 equals the approved `tailored.sha256`.
7. **Gate 6, unresolved attempts** — `open_blockers()` count ≤ `max_open_blockers`.
8. **Gate 7, duplicate posting** — `already_applied(job_id, company, title)` finds no attempt for the same role under another id.
9. **Gate 8, Gmail** — when `require_gmail` and not Naukri: Gmail configured and `health()` OK. Every gate failure leaves **no attempt row**.
10. **Claim** — `expire_stale` (old `started` rows), then `attempts.claim(...)`; the [[Partial unique index]] refuses a second blocking attempt (`AttemptBlocked` → `refused`).
11. **Refill and verify** (`_fill_and_click`, one page, `submit_headless` setting) — `ch.fill_form` again; `refused` / `error` raise; `compare_readback` finds any difference → snapshot, `finish(not_sent)`, outcome `changed` → back through `fill_form` → `prepare` → **your approval again**. `submit_button()` must be visible and enabled. Every exception here is still before the click → `not_sent`, `refused`.
12. **Write ahead** — `attempts.mark_clicked(aid)` (durable, `synchronous=FULL`), **then** `button.click()`.
13. **After the click nothing raises** — `wait_outcome`: `confirmed`, `otp` (→ `_wait_for_code`, `record_otp`, `enter_code`, wait again), `form_error` (the site refused) or none. Then, unless confirmed, refused, or the code never came, `_wait_for_receipt` may confirm it from the company's mail. `finish(confirmed | submit_unconfirmed)` with URL, text, code, notes and an after-click screenshot.
14. **The unknown goes to you** — `unconfirmed` → `check_sent` pause; `jobhunt sent <#> confirmed|not_sent` resumes, and `record` writes your answer into the attempt.

```mermaid
flowchart TD
    A[approve] --> G1{gates 1-2}
    G1 -- dry run --> R[record]
    G1 --> L{last attempt?}
    L -- clicked --> CS[check_sent]
    L -- confirmed --> R
    L -- none / not_sent --> G{gates 3-8}
    G -- fail --> R
    G --> C[claim attempt] --> F[refill + compare]
    F -- differs --> FF[fill_form]
    F --> M[mark_clicked] --> K[click] --> W{confirmation?}
    W -- yes --> R
    W -- no --> CS --> R
```

## Naukri (M7)

`_apply_on_naukri` uses your attached Chrome: `reread` must show Apply (else `not_sent`, `refused`), a before-click screenshot, **`mark_clicked` before `click_apply`** (the click may itself be the application), then `run_drawer` with `_drawer_answerer`: (1) the answer you approved for that very question (fitted to the options), (2) `rules_then_bank` (rules over facts, then your saved answers). Never an LLM. Outcomes: "Applied" text or badge → `confirmed`; stopped before a Save **and** the page offers Apply again → `attempts.withdrawn` (the one automatic "not sent" after a click) and, if it was a question, `new_questions` with the question added to `reading`; anything else → `submit_unconfirmed`.

## Design decisions

[[ADR-030-live-submit-protocol]] · [[ADR-031-gmail-security-codes]] · [[ADR-036-naukri-apply-after-approval]] · [[ADR-020-approval-binding]] · [[ADR-043-forms-in-your-chrome]]

## Concepts used

[[At most once]] · [[Write-ahead record]] · [[Partial unique index]] · [[Attempt lifecycle]] · [[Permission in context]] · [[Approval packet hash]] · [[Read-back]] · [[Security codes]] · [[Dry run vs live]] · [[Interrupts]] · [[Conditional edges]]

## Libraries

[[lib-langgraph]] · [[lib-playwright]] · [[lib-google-api-python-client]] · [[lib-pydantic]]

## Config and data

[[config-settings]] (`[submit]`, `[naukri] drawer_max_steps`, `drawer_wait_seconds`, `[browser] submit_headless`) · [[table-attempts]] · [[table-otp_codes]] · [[Artifacts folder]] (`submits/`, `snapshots/`)

## Tests

[[Test suite#test_submit_flow.py]] · [[Test suite#test_attempts.py]] · [[Test suite#test_naukri_flow.py]] · [[Test suite#test_application.py]]

## Gotchas

- `# LEARN:` record the click **before** making it: dying between the two lines leaves "clicked" and you are asked; the other order could silently send twice.
- `# LEARN:` no thank-you page is not "not sent": live Greenhouse submits were confirmed by a receipt mail 20-80 s after the page wait gave up. The receipt is never trusted when the emailed code was not entered.
- `# LEARN:` on Naukri the Apply click may be the application (no questions), so it is recorded first like any submit click.
- `# LEARN:` the one automatic `not_sent` after a click needs evidence: drawer closed before Save **and** the job page offers Apply again.

## Related

[[pkg-apply]] · [[apply-nodes]] · [[apply-graph]] · [[core-attempts]] · [[apply-channels-greenhouse]] · [[apply-channels-portal]] · [[apply-channels-naukri]] · [[Runbook - live submit]] · [[Ch13-side-effects]] · [[Safety model]]
