---
type: config
tags: [jobhunt/config, jobhunt/gmail]
source: src/jobhunt/core/gmail.py, src/jobhunt/cli.py, docs/gmail-setup.md
milestone: M6
aliases: [gmail_client.json, gmail_token.json, Gmail token]
---

# data-gmail-credentials

> **Two gitignored files that let jobhunt read (never send or delete) your Gmail: the OAuth client and the token made from it.**

## The files

| File (default path) | What | Made by |
|---|---|---|
| `data/gmail_client.json` | OAuth client JSON downloaded from Google Cloud; must be of type **"Desktop app"** (top-level key `installed`) | you, following `docs/gmail-setup.md` |
| `data/gmail_token.json` | authorized-user credentials (incl. refresh token) with scope `gmail.readonly` only | `jobhunt gmail-login` |

Both paths can be changed with `--client` / `--token`. The token's location is what the app uses:
`[gmail] token_path` in [[data-preferences]] (relative paths resolve from the project root, so the scheduled task finds it).

## Login flow (`login()` in [[core-gmail]])

1. Check the client file exists and is an `installed` client (a web client would need a registered redirect).
2. `InstalledAppFlow.from_client_secrets_file(..., scopes=[gmail.readonly])` → `run_local_server(port=0, prompt="consent")`: a one-off server on 127.0.0.1 receives the code; PKCE protects it ([[lib-google-auth-oauthlib]]).
3. Verify `gmail.readonly` was granted, write the token JSON.
4. [[cli]] appends `[gmail] token_path` to `data/preferences.toml` if unset.

## Who uses the token

`GmailReader` in [[core-gmail]] (built by [[core-services]] when `token_path` is set) via [[lib-google-api-python-client]]:
security codes after a live submit ([[apply-submit]], [[ADR-031-gmail-security-codes]]) and the
[[Tracker (graph)]] ([[tracker-nodes]]). `[submit] require_gmail` refuses live submits without it.

## Related

- [[Runbook - Gmail login]]
- [[ADR-042-gmail-login]]
- [[core-gmail]]
- [[lib-google-auth-oauthlib]]
- [[Security codes]]
- [[data-folder]]
