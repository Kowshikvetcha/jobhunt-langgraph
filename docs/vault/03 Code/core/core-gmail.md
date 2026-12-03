---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/gmail, jobhunt/tracker]
source: src/jobhunt/core/gmail.py
milestone: M6b
aliases: [core/gmail.py, jobhunt.core.gmail, GmailReader, gmail login]
---

# core/gmail.py

> **Read-only Gmail access: the health check before live submits, the emailed security code and receipt after a click, the tracker's message reads, and `login()`, which creates the read-only token.**

## Purpose

Some Greenhouse boards answer a submit with "enter the 8-character security code we emailed you". This module reads that code from your mailbox under strict rules and never guesses it. It also finds "thank you for applying" receipts, lists and reads mail for the [[Tracker (graph)]], and runs the one-time OAuth consent that produces a `gmail.readonly` token.

## Where it sits

- **Built by:** [[core-services]] (`GmailReader(token_path)`, only when `[gmail] token_path` is set).
- **Used by:** [[apply-submit]] (health, `security_code`, `receipt`), [[tracker-nodes]] (`list_since`, `meta`, `body`), [[cli]] (`gmail-login`, `doctor`).
- **Calls:** `normalize_company` from [[core-attempts]] and `html_to_text` from [[discover-sources-text]]. The Google client is synchronous, so callers wrap calls in `asyncio.to_thread`.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `OTP_ARRIVAL_SLACK_S` | const | 5 s: mail older than the click minus this is ignored |
| `OTP_ANCHOR` / `OTP_ANCHOR_WINDOW` | consts | "security code" or "verification code"; look 80 characters after it |
| `OTP_QUERY` / `RECEIPT_QUERY` | consts | Gmail searches by subject, `newer_than:1d` |
| `READONLY_SCOPE` | const | `gmail.readonly`: read only, no send, delete or labels |
| `INBOX_QUERY` | const | excludes sent, drafts, chats, spam, trash and your own mail |
| `GmailUnavailable` | exception | no token, unreadable client file, scope not granted |
| `login(client_file, token_file, open_browser)` | function | installed-app OAuth flow; refuses non-Desktop clients; writes the token only if read access was granted |
| `mentions_company(text, company)` | function | normalised whole-word match |
| `otp_candidates(text)` | function | 8 characters of A–Z/0–9 with at least one digit |
| `otp_from_message(text, company, subject)` | function | codes anchored after the phrase; company checked in subject + body |
| `is_receipt(subject, body, company)` | function | receipt wording in the subject and the company named |
| `message_text(payload)` | function | text/plain parts, else visible HTML text with style/script/head removed |
| `GmailReader.list_since(after, limit)` | method | message ids, paged 500 at a time |
| `.meta(id)` | method | sender, subject, date, snippet: no body downloaded |
| `.body(id)` | method | full message text (tracker, on request) |
| `.health()` | method | `(ok, detail)`; a `RefreshError` says "run `jobhunt gmail-login`" |
| `.receipt(since, company)` | method | subject of a matching receipt, or None |
| `.security_code(since, company, used)` | method | newest unused code since the click, or None |

## How it works

A security code is accepted only if all of these hold:

1. the mail arrived at or after the click (5 s slack);
2. the code sits within 80 characters after "security code" or "verification code" in the body;
3. it is 8 characters of A–Z/0–9 with at least one digit;
4. when the company is known, the mail names it in the subject or body;
5. it is not in the used-codes ledger ([[table-otp_codes]], via [[core-attempts]]).

## Design decisions

- [[ADR-031-gmail-security-codes]] — how a code is found and why it is never guessed.
- [[ADR-042-gmail-login]] — `jobhunt gmail-login` and the read-only scope.
- [[ADR-038-mail-privacy]] — metadata first, bodies only on request, never stored.

## Concepts used

[[Security codes]] · [[Fail closed]] · [[Privacy model]] · [[Read-back]]

## Libraries

[[lib-google-api-python-client]] · [[lib-google-auth-oauthlib]] · [[lib-python-stdlib]] (`base64`, `html`, `re`, `threading`)

## Config and data

`[gmail] token_path` in [[config-settings]]; the OAuth client file and token are described in [[data-gmail-credentials]].

## Tests

[[Test suite#test_attempts.py]] (code extraction and receipts) · [[Test suite#test_gmail_login.py]] (login flow, client-type checks) · [[Test suite#test_tracker.py]] (reads with a fake service).

## Gotchas

- Gmail errors **propagate**: an expired token must not look like "no mail yet".
- `# LEARN:` Google's API client is not thread-safe, and the tracker reads bodies from several worker threads, so there is one client per thread (`threading.local`).
- `# LEARN:` the installed-app flow runs a one-off server on 127.0.0.1, swaps the code for tokens with PKCE, and asks again with `prompt=consent` so a refresh token is always returned.
- `# LEARN:` the first live code mail named the company only in its **subject**. Checking the body alone turned a real code away, so subject and body are both checked.
- `<style>` and `<script>` are removed before HTML is reduced to text, so a colour code can never look like a security code.
- A token from an OAuth client still in "Testing" expires after 7 days.

## Related

- [[Security codes]]
- [[apply-submit]]
- [[tracker-nodes]]
- [[Runbook - Gmail login]]
- [[data-gmail-credentials]]
- [[CLI reference#jobhunt gmail-login]]
- [[pkg-core]]
