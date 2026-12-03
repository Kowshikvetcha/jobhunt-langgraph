---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook]
source: src/jobhunt/web/app.py
milestone: M9
aliases: [Use the console]
---

# Runbook - console

> **Run the local web console and take decisions from the browser instead of the CLI.**

## Steps

1. `jobhunt console --open` — serves on `http://127.0.0.1:8765` (`--port` to change).
2. **Overview** — what needs you, last daily run.
3. **Applications** — open one: packet, read-back, questions, history.
   - Answer questions in the form; approve or reject.
   - Live send: tick *send* **and** type the company name.
   - Handoff / unconfirmed: the applied/skipped and confirmed/not-sent buttons.
4. **Not applied** — qualified jobs; *Start* opens a new attempt (refused if already sent).
5. **Progress & mail** — stages, unmatched mail, *Track* with live progress.
6. **Daily run** — status and history.
7. Stop with Ctrl+C.

## If a button says busy

Another process holds the thread's lease (e.g. the daily run). Normal actions are queued and done by the next run's requests step; live approvals, continue and start ask you to retry later ([[Resume requests queue]]).

## Safety notes

- Local only: bound to 127.0.0.1, Host checked, CSRF token and `Origin` checked on every POST ([[Content Security Policy]]).
- Don't expose it with a tunnel or `0.0.0.0` — it has no login.

## Related

- [[Web console]]
- [[CLI reference#jobhunt console]]
- [[Runbook - review and approve]]
- [[Runbook - live submit]]
- [[ADR-044-console-redesign]]
- [[Operations MOC]]
