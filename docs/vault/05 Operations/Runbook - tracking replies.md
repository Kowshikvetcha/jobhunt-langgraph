---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook]
source: src/jobhunt/tracker/, src/jobhunt/cli.py
milestone: M8
aliases: [Track mail]
---

# Runbook - tracking replies

> **Sort recruiter mail into stages — confirmation, assessment, interview, offer, rejection — and fix the few the tracker could not match.**

## Steps

1. Gmail connected ([[Runbook - Gmail login]]).
2. `jobhunt track` — default looks back to the last run (max 30 days, 300 mails). Free check: `--no-llm` (rules only).
3. `jobhunt progress` — applications with their latest stage.
4. `jobhunt mail list --unmatched` — mail about a job that code could not tie to an application.
5. Link by hand: `jobhunt mail link MAIL_ID JOB_ID`.
6. In the console: Progress & mail → Track (live progress over SSE), link form per mail.

## How matching works

Rules drop newsletters and job alerts; the LLM labels the rest in batches of 6; code matches by company and sender domain to applications you sent. Stages only move forward ([[Job progress stages]]).

## Safety notes

- Mail bodies are masked and stored locally; only short excerpts go to the model ([[ADR-038-mail-privacy]]).
- A wrong link is harmless — re-link it.
- To ignore a sender for good, see [[Where to change things]].

## Related

- [[Tracker (graph)]]
- [[CLI reference#jobhunt track]]
- [[CLI reference#jobhunt mail link]]
- [[table-mail]]
- [[Operations MOC]]
