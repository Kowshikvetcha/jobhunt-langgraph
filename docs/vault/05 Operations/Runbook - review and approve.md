---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook]
source: src/jobhunt/cli.py, src/jobhunt/apply/driver.py
milestone: M3
aliases: [Approve, Pending work]
---

# Runbook - review and approve

> **Clear every paused application thread: review needs_me jobs, answer questions, check the packet, approve or reject, and answer handoffs.**

## Steps

1. `jobhunt pending` — lists each paused application and its pause kind.
2. Per kind:

| Pause | Do | Command |
|---|---|---|
| `review` | decide whether a needs_me job is worth it | `jobhunt approve APP` / `jobhunt reject APP` |
| `questions` | answer the open questions (option numbers work) | `jobhunt answer APP --set q1=Yes --set q4=2` |
| `approve` | read the packet, then decide | `jobhunt review APP [--open]`, then `approve` / `reject` |
| `handoff` | apply by hand on the site, then say so | `jobhunt done APP applied` or `skipped` |
| `check_sent` | look for the confirmation mail/page | `jobhunt sent APP confirmed` or `not_sent` |

3. In `review`, check: the answers, the tailored résumé (artifacts folder), the **read-back** (every field as the page shows it), open blockers.
4. `jobhunt approve APP` in dry-run mode ends the thread with a recorded dry run; nothing is sent.
5. If a thread stopped (crash, timeout): `jobhunt continue APP`.
6. Look back with `jobhunt history APP`.

## Safety notes

- An approval is bound to the packet hash: if the form, answers or résumé change after you looked, you are asked again ([[Approval packet hash]]).
- Your answers are saved to the bank and reused for similar questions — answer as you would on any form ([[Answer bank]]).
- Sending for real is a separate step: [[Runbook - live submit]].

## Related

- [[Application (graph)]]
- [[Answers (subgraph)]]
- [[CLI reference#jobhunt approve]]
- [[CLI reference#jobhunt answer]]
- [[Runbook - console]]
- [[Hand-off]]
- [[Operations MOC]]
