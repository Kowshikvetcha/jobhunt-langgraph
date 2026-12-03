---
type: config
tags: [jobhunt/config]
source: src/jobhunt/core/settings.py
milestone: M0
aliases: [preferences.toml, data/preferences.toml]
---

# data-preferences

> **`data/preferences.toml` — your overrides of `config/settings.toml`. Gitignored. Same sections and keys; anything you set wins.**

## Schema

Exactly the schema of [[config-settings]]: any `[section]` / key from there. It is optional; a missing file
means "all defaults".

## How it is merged

`load_layered_toml(public, private)` in [[core-settings]] reads `config/settings.toml`, then this file, with
`deep_merge`: **tables merge recursively, values replace** (a list you set replaces the default list, it
does not extend it). The result is validated by `AppSettings`, so a typo in a value fails at startup.

## What typically goes here

The public defaults are deliberately neutral; the real tuning is personal:

- `[triage.gates]` — your country / cities, years, stack weights, staffing policy.
- `[naukri]` — `enabled = true`, keywords, cities.
- `[submit] enabled = true` — the live-submit master switch (off by default).
- `[runner] chrome_command` — your Chrome path and profile folder.
- `[gmail] token_path` — **written by** `jobhunt gmail-login` if unset: it appends a `[gmail]` table to the file (appending keeps your comments; a TOML rewriter would drop them) ([[cli]]).

## Related

- [[config-settings]]
- [[core-settings]]
- [[data-folder]]
- [[Where to change things]]
- [[ADR-006-personal-data]]
- [[Runbook - first-time setup]]
