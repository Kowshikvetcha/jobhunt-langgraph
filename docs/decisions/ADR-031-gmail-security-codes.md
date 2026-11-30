# ADR-031: Gmail is read for security codes, with a configured token, and its errors propagate

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M6b

## Context
Some Greenhouse boards answer a submit with "enter the 8-character security
code we emailed you". Without the code the submit never completes, and after
a click that means an unconfirmed attempt. The old pipeline read the code with
the Gmail API and an authorized-user token kept outside the repository, with
anchored extraction and a company check after an incident where an unrelated
8-character string looked like a code. The tracker (M8) will read Gmail too.

## Options considered
1. **Ask you for the code** every time (an interrupt after the click). Safe, but the code expires and you may not be at the keyboard.
2. **IMAP with an app password.** Another credential to store; weaker scoping.
3. **Gmail API** (`google-api-python-client`) with an authorized-user token file whose path is configured (`[gmail] token_path`), used read-only.

## Decision
Option 3: `core.gmail.GmailReader`, `services.gmail` (None when no token is set).
- `health()`: `users.getProfile`; a gate before every live submit (`[submit] require_gmail`).
- `security_code(since, company, used)`: mail matching `subject:"security code"` from the last day, received at or after the click (5 s slack); the text/plain part, else visible HTML text (styles and scripts dropped); only `[A-Z0-9]{8}` tokens with a digit within 80 characters after "security code"; only from a mail that names the company; never a code in `otp_codes`.
- Errors propagate (an expired token is not "no mail yet"); calls run in `asyncio.to_thread`.
- The token path lives in gitignored `data/preferences.toml`; the token is never copied into the repo or logged.

## Consequences
- A code arrives and is entered within `otp_timeout_seconds` (480 s), polled every `otp_poll_seconds`; otherwise the attempt is unconfirmed and you are asked.
- Live submits are refused while Gmail is unreadable.
- The same reader serves the tracker in M8.

## Links
- https://developers.google.com/gmail/api/reference/rest
- `src/jobhunt/core/gmail.py`, `src/jobhunt/apply/submit.py` (`_wait_for_code`)
- `tests/test_attempts.py` (extraction), `tests/test_submit_flow.py` (a code entered)
