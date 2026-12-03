---
type: library
tags: [jobhunt/library, jobhunt/gmail]
source: pyproject.toml, uv.lock, src/jobhunt/core/gmail.py
aliases: [google-auth-oauthlib, InstalledAppFlow]
---

# lib-google-auth-oauthlib

> **The OAuth "installed app" flow behind `jobhunt gmail-login`. With one consent in your browser, jobhunt gets its own read-only Gmail token.**

## Version
- `google-auth-oauthlib>=1.2` (runtime); locked **1.5.0**. It was added after M10, when the project went live ([[ADR-042-gmail-login]]).

## Why it was chosen
- [[ADR-042-gmail-login]]: jobhunt's own OAuth client and token. Borrowing another app's token or using a service account were rejected (the latter isn't available for personal Gmail).

## Where it is used
- [[core-gmail]] `login()`: `InstalledAppFlow.from_client_secrets_file(client_file, scopes=["...gmail.readonly"])`, then `flow.run_local_server(port=0, prompt="consent", open_browser=..., timeout_seconds=...)`. A one-off server on 127.0.0.1 receives the redirect, and PKCE protects the code.
- It accepts only a "Desktop app" client file (`installed`) and saves nothing unless read access was granted. [[cli]] `gmail-login` saves the token and adds `[gmail] token_path` only if no `[gmail]` table exists ([[CLI reference#jobhunt gmail-login]]).

## Gotchas
- While the Google app is in "Testing", tokens expire after 7 days.
- The token can read all mail, so it stays in gitignored `data/` ([[data-gmail-credentials]]).
- Tests replace `InstalledAppFlow.from_client_secrets_file` with monkeypatch ([[Test suite#test_gmail_login.py]]).

## Related
- [[lib-google-api-python-client]]
- [[Runbook - Gmail login]]
- [[Privacy model]]
- [[data-folder]]
