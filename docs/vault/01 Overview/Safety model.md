---
type: overview
tags: [jobhunt/overview, jobhunt/safety]
source: README.md, src/jobhunt/apply/submit.py, src/jobhunt/core/attempts.py, src/jobhunt/web/app.py
milestone: M6b
aliases: [Safety, Safety by design, What never happens automatically]
---

# Safety model

> **A human approves every submit, bound to a hash of exactly what they saw; a click is recorded before it is made and never repeated; anything uncertain becomes a question to you.**

## The layers, from outside in

```mermaid
flowchart TB
    A["apply --live<br/>(mode=live in thread state)"] --> B["[submit] enabled = true<br/>(your preferences)"]
    B --> C["approve --submit + company name typed<br/>(allow_submit in THIS run's context)"]
    C --> D["submit node gates<br/>packet hash · clean fill · résumé hash · blockers · already applied · Gmail"]
    D --> E["claim attempt<br/>(partial unique index)"]
    E --> F["refill + read back = approved?"]
    F --> G["mark_clicked (fsync) → click"]
    G --> H{"confirmation?"}
    H -- yes --> I[confirmed]
    H -- "no / error" --> J["submit_unconfirmed → ask you (check_sent)"]
```

## 1. Nothing is sent without you

| Guard | How | Note |
|---|---|---|
| Three explicit acts | `jobhunt apply --live`, `[submit] enabled = true`, `jobhunt approve <#> --submit` with the company name typed (console: tick "send it" + type it) | [[Runbook - live submit]] |
| Mode fixed in state | `mode` is decided when the thread starts and checkpointed; a dry-run thread can never submit | [[Dry run vs live]], [[ADR-020-approval-binding]] |
| Permission in context | `AppContext.allow_submit` is set only for a run you start to submit; it is never saved in the thread, so a later resume (daily run, queue) carries none | [[Permission in context]], [[core-context]] |
| Approval bound to a packet hash | the packet (job, triage, résumé file + SHA-256, every answer, the form as read back, mode) is hashed; an approval for another hash is refused and asked again | [[Approval packet hash]] |
| The daily run never submits | it starts threads (even live ones) but never with permission | [[Daily run]], [[ADR-039-daily-runner]] |
| A live approval is never queued | the console queues decisions while the run holds a thread, but not a live approval: it must happen while you watch | [[Resume requests queue]], [[ADR-040-web-console]] |

## 2. At most once

- **Write-ahead attempts:** every live try is a row in [[table-attempts]] on a `synchronous=FULL` connection: `started → submit_clicked → confirmed | submit_unconfirmed`, or `started → not_sent` ([[Attempt lifecycle]], [[Write-ahead record]]).
- **Database-enforced:** a [[Partial unique index]] allows one blocking attempt per job, even across processes.
- **First lines of `submit`:** a recorded click is never clicked again (you are asked); a `confirmed` one is reported; this thread's dead `started` attempt is closed as `not_sent`.
- **Click recorded before it is made:** if the process dies between the two lines, the row says "clicked" and you are asked; the other order could send twice.
- **Refill must read back what you approved:** any difference → nothing clicked, `not_sent`, back to `fill_form` → new packet → your approval ([[Read-back]]).
- **Every error after the click** is `submit_unconfirmed`, never a raised exception; the thread pauses at `check_sent` and `jobhunt sent <#> confirmed|not_sent` resolves it.
- **Gates:** unresolved attempts > `max_open_blockers` (2) stop all submitting; `already_applied` matches company + title across job ids.
- Code in [[apply-submit]] and [[core-attempts]]; decision [[ADR-030-live-submit-protocol]]; concept [[At most once]].

## 3. No guessing

- Rules answer only from confirmed facts in `data/facts.toml` ([[Facts file]], [[ADR-022-facts-and-sensitive-answers]]).
- An LLM answer needs a judge's check, and **never** covers legal (work authorisation), salary or self-identification questions.
- Optional questions nothing reliable answers are left blank; required ones are asked.
- Résumé claims must cite your original bullets; code rules then a judge check them; failures revert to your wording ([[Evaluator-optimizer]], [[Citations]]).
- The form filler fails closed: a value it cannot read back counts as wrong ([[Fail closed]]).

## 4. Prompt injection

- The only agent ([[Form agent]]) has no tool that can type, navigate off-site or submit; its answer is field keys and snippet ids that code checks ([[Prompt injection defence]], [[ADR-033-form-agent-constrained-reader]]).
- A `wrap_tool_call` guard refuses every tool once the page leaves the posting's site.
- Mail and pages are data, never instructions; the tracker checks each batch answer against its own email's quote.

## 5. Sites and bot checks

- Captchas and bot checks are **never solved or bypassed** — those applications are handed to you ([[Hand-off]], [[ADR-034-handoff-to-you]]). Making the browser "look human" was explicitly rejected ([[ADR-043-forms-in-your-chrome]]).
- Naukri: your approval comes **before** the Apply click (the click may itself apply); the drawer is answered only from approved answers, rules over facts and the bank — never an LLM; anything else closes the drawer before its Save and comes back to you. "Not sent" is recorded only with the page's evidence ([[ADR-036-naukri-apply-after-approval]]).
- Only the posting's site and the ATS's domains are ever visited for a form ([[ADR-032-portal-forms-read-from-the-page]]).

## 6. The console is a page that can send

127.0.0.1 only; requests for another `Host` refused (DNS rebinding); a per-process token and an `Origin` check on every POST; Jinja2 autoescape; files only from `state/artifacts`; a strict [[Content Security Policy]] with no inline code ([[Web console]], [[ADR-040-web-console]], [[ADR-044-console-redesign]]).

## 7. Spending and reading

- A daily LLM spend cap is a hard stop ([[LLM budget]], [[ADR-008-llm-budget]]).
- Gmail access is read-only (`gmail.readonly`) ([[ADR-042-gmail-login]]).

## Related

- [[Privacy model]]
- [[Runbook - live submit]]
- [[Application (graph)]]
- [[ADR-030-live-submit-protocol]]
- [[Ch13-side-effects]]
- [[At most once]]
- [[Permission in context]]
- [[Hand-off]]
