---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook, jobhunt/gmail]
source: docs/gmail-setup.md, src/jobhunt/core/gmail.py
milestone: M10
aliases: [Gmail setup, Connect Gmail]
---

# Runbook - Gmail login

> **Give jobhunt read-only access to your Gmail: a Google Cloud OAuth client once, then `jobhunt gmail-login`.** Full walkthrough: `docs/gmail-setup.md`.

## Part 1 — Google Cloud (once)

1. Create a Google Cloud project and enable the **Gmail API**.
2. OAuth consent screen: type External; add yourself as a test user; scope `gmail.readonly` only.
3. Create an OAuth client of type **Desktop app**; download the JSON to `data/gmail_client.json`.
4. While the app is in "Testing", tokens expire after 7 days — publish the app (no verification needed for personal use) to avoid weekly logins.

## Part 2 — log in

1. `jobhunt gmail-login` — a browser opens; approve read-only access. Headless machine: `--no-browser` and paste the code.
2. The token is saved to `data/gmail_token.json` and `[gmail] token_path` is set.
3. `jobhunt doctor` — "gmail" should be green.

## What uses it

- Security codes and receipts after a live submit ([[Security codes]]).
- The [[Tracker (graph)]] (`jobhunt track`, the daily run's track step).

## Safety notes

- Read-only scope: jobhunt cannot send, delete or label mail.
- Client and token files are secrets in `data/` — never commit or share ([[data-gmail-credentials]]).
- Revoke any time at your Google account's third-party access page; delete the token file.

## Related

- [[CLI reference#jobhunt gmail-login]]
- [[ADR-042-gmail-login]]
- [[core-gmail]]
- [[Runbook - tracking replies]]
- [[Runbook - live submit]]
- [[Operations MOC]]
