# ADR-042: Gmail access through jobhunt's own read-only token (`jobhunt gmail-login`)

- **Status:** accepted
- **Date:** 2026-12-01
- **Milestone:** after M10 (going live)

## Context
M6b (security codes) and M8 (tracker) read Gmail through an authorized-user
token file named by `[gmail] token_path`; jobhunt had no way to create one.
The old pipeline used a token belonging to another app on this machine. jobhunt
only reads mail.

## Options considered
1. **Reuse the other app's token**: no setup. But its permissions may be
   wider than reading, its owner may revoke or replace it, and jobhunt would
   depend on a file it doesn't own.
2. **A service account**: not available for personal Gmail (domain-wide
   delegation needs Google Workspace).
3. **jobhunt's own OAuth client and token** (installed-app flow): ten minutes
   of setup in Google Cloud, then one consent.

## Decision
Option 3. `jobhunt gmail-login` (`core.gmail.login`):
- requests **only `gmail.readonly`**, offline access (a refresh token) and
  `prompt=consent`; a local redirect on 127.0.0.1 with PKCE
  (`google-auth-oauthlib`'s `InstalledAppFlow`, new dependency);
- accepts only a **Desktop app** client file, and saves nothing unless read
  access was granted;
- saves the token to `data/gmail_token.json` (gitignored) and adds
  `[gmail] token_path` to `data/preferences.toml` only if no `[gmail]` table
  exists (appending keeps the file's comments; an existing setting is left to you);
- a relative `token_path` is read from the project root (the scheduled task
  starts elsewhere);
- an expired or revoked token makes `doctor` say to run `gmail-login` again.

## Consequences
- Setup steps in [docs/gmail-setup.md](../gmail-setup.md).
- While the Google app is in "Testing", its tokens expire after 7 days;
  publishing it (unverified, private) avoids that at the cost of a warning on
  the consent page.
- The token can read all mail: it stays in `data/`, never committed.

## Links
- https://developers.google.com/identity/protocols/oauth2/native-app
- https://developers.google.com/gmail/api/auth/scopes
- `src/jobhunt/core/gmail.py` (`login`), `src/jobhunt/cli.py` (`gmail-login`),
  `tests/test_gmail_login.py`; ADR-031, ADR-037/038
