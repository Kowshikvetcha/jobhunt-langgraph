---
type: adr
tags: [jobhunt/adr, jobhunt/browser, jobhunt/mail]
source: docs/decisions/ADR-031-gmail-security-codes.md
milestone: M6b
aliases: [ADR-031, "ADR 031", Gmail security codes]
---

# ADR-031: Gmail is read for security codes, with a configured token, and its errors propagate

> **`core.gmail.GmailReader` reads emailed submit codes read-only through the Gmail API: only mail since the click, anchored extraction, a company check, never a reused code; Gmail health is a gate before every live submit.**

## Status
Accepted · **M6b** · 2026-11-30

## Context
- Some Greenhouse boards answer a submit with "enter the 8-character security code we emailed you"; without it, the attempt stays unconfirmed.
- The old pipeline used the Gmail API with anchored extraction and a company check, after an unrelated 8-character string once looked like a code. The tracker (M8) reads Gmail too.

## Decision
- **Gmail API** (`google-api-python-client`) with an authorized-user token file at `[gmail] token_path`, read-only; `services.gmail` is `None` when no token is set.
- `health()` (`users.getProfile`) gates every live submit (`[submit] require_gmail`).
- `security_code(since, company, used)`: mail matching "security code" from the last day, received at or after the click (5 s slack); text/plain else visible HTML text; only `[A-Z0-9]{8}` tokens with a digit within 80 characters after "security code"; only from mail naming the company; never a code already in `otp_codes`.
- Errors propagate (an expired token is not "no mail yet"); calls run in `asyncio.to_thread`.
- The token path lives in gitignored preferences; the token is never copied into the repo or logged.

## Alternatives considered
| Option | Verdict |
|---|---|
| Ask you for the code every time | the code expires; you may be away |
| IMAP with an app password | another credential; weaker scoping |
| **Gmail API, read-only token** (chosen) | scoped, reusable by the tracker |

## Consequences / trade-offs
- A code is entered within `otp_timeout_seconds` (480 s), polled every `otp_poll_seconds`; otherwise the attempt is unconfirmed and you are asked.
- Live submits are refused while Gmail is unreadable.
- Later fix (chapter 13): the company is checked against subject + body, since one ATS names it only in the subject.

## Where in the code
- [[core-gmail]] — `GmailReader.health`, `security_code`, `otp_from_message`
- [[apply-submit]] — `_wait_for_code`
- [[apply-channels-greenhouse]] — `enter_code`
- [[table-otp_codes]] · [[data-gmail-credentials]]
- [[Test suite#test_attempts.py]] · [[Test suite#test_submit_flow.py]]

## Concepts
- [[Security codes]] · [[Errors as data]] — and why these errors are *not* data
- [[Fail closed]]

## Related ADRs
- [[ADR-030-live-submit-protocol]] · [[ADR-037-tracker-rules-batched-llm-code-match]]
- [[ADR-042-gmail-login]] — how the token is now created

## Related
- [[Decisions MOC]]
- [[Ch13-side-effects]]
- [[Runbook - Gmail login]]
- [[lib-google-api-python-client]]
