---
type: library
tags: [jobhunt/library, jobhunt/gmail]
source: pyproject.toml, uv.lock, src/jobhunt/core/gmail.py
milestone: M6
aliases: [google-api-python-client, googleapiclient, Gmail API]
---

# lib-google-api-python-client

> **Google's API client, used only for the Gmail API, read-only. It finds emailed security codes after a submit and feeds the reply tracker.**

## Version
- `google-api-python-client>=2.150` (runtime); locked **2.202.0**. It brings `google-auth` (2.63.1). Added in M6b.

## Why it was chosen
- [[ADR-031-gmail-security-codes]]: Gmail API with an authorized-user token file at `[gmail] token_path`. IMAP with an app password was rejected.
- [[ADR-037-tracker-rules-batched-llm-code-match]] / [[ADR-038-mail-privacy]]: the same reader serves the tracker (M8).

## Where it is used
- [[core-gmail]] `GmailReader`: `Credentials.from_authorized_user_file(...)` and `build("gmail", "v1", credentials=creds, cache_discovery=False)`. It calls `users().messages().list(userId="me", q=...)`, `.get(format="full")` and `users().getProfile()` (the `health()` gate before a live submit).
- Callers: [[apply-submit]] (security codes), [[tracker-nodes]], [[core-services]], [[runner]], [[web-app]], [[cli]].

## Gotchas
- The client is synchronous, so every call runs in `asyncio.to_thread`. It isn't thread-safe either, so the reader keeps **one service per thread** (`threading.local`).
- Errors propagate: an expired token is not "no mail yet". `RefreshError` (revoked, or a 7-day token from a "Testing" app) tells you to run `jobhunt gmail-login`.
- Codes are accepted only next to "security code", only from mail that names the company, and never if already used ([[table-otp_codes]]).

## Related
- [[lib-google-auth-oauthlib]]
- [[data-gmail-credentials]]
- [[Security codes]]
- [[Runbook - Gmail login]]
- [[Test suite#test_attempts.py]]
