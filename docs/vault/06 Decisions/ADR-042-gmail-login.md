---
type: adr
tags: [jobhunt/adr, jobhunt/mail]
source: docs/decisions/ADR-042-gmail-login.md
milestone: "after M10"
aliases: [ADR-042, "ADR 042", Gmail login decision]
---

# ADR-042: Gmail access through jobhunt's own read-only token (`jobhunt gmail-login`)

> **jobhunt's own Desktop OAuth client and an installed-app flow (PKCE, 127.0.0.1 redirect) that requests only `gmail.readonly`; the token is saved to gitignored `data/gmail_token.json`.**

## Status
Accepted · **after M10** (going live) · 2026-12-01

## Context
- Security codes (M6b) and the tracker (M8) read Gmail through a token file named by `[gmail] token_path`, but jobhunt had no way to create one.
- The old pipeline used a token belonging to another app on the machine. jobhunt only reads mail.

## Decision
- **Option 3.** `jobhunt gmail-login` (`core.gmail.login`):
  - requests **only `gmail.readonly`**, offline access (a refresh token) and `prompt=consent`; local redirect on 127.0.0.1 with PKCE (`google-auth-oauthlib`'s `InstalledAppFlow`, a new dependency);
  - accepts only a **Desktop app** client file; saves nothing unless read access was granted;
  - saves the token to `data/gmail_token.json` and adds `[gmail] token_path` to `data/preferences.toml` only if no `[gmail]` table exists (comments kept; an existing setting is left to you);
  - a relative `token_path` is read from the project root (the scheduled task starts elsewhere);
  - an expired or revoked token makes `doctor` say to run `gmail-login` again.

## Alternatives considered
| Option | Verdict |
|---|---|
| Reuse another app's token | permissions may be wider; its owner may revoke it; a dependency on a file jobhunt doesn't own |
| A service account | not available for personal Gmail (needs Workspace delegation) |
| **Own OAuth client + token** (chosen) | ten minutes of setup, one consent |

## Consequences / trade-offs
- Setup steps live in `docs/gmail-setup.md`.
- While the Google app is in "Testing" its tokens expire after 7 days; publishing it (unverified, private) avoids that at the cost of a consent-page warning.
- The token can read all mail: it stays in `data/`, never committed.

## Where in the code
- [[core-gmail]] — `login`
- [[cli]] — `gmail-login`, `doctor`
- [[data-gmail-credentials]] · [[data-preferences]]
- [[Test suite#test_gmail_login.py]]

## Concepts
- [[Security codes]] · [[Job progress stages]] — the two features that need the token
- [[Env isolation]] — the same "own, explicit credentials" stance

## Related ADRs
- [[ADR-031-gmail-security-codes]] · [[ADR-037-tracker-rules-batched-llm-code-match]] · [[ADR-038-mail-privacy]]

## Related
- [[Decisions MOC]]
- [[Runbook - Gmail login]]
- [[CLI reference#jobhunt gmail-login]]
- [[lib-google-auth-oauthlib]]
