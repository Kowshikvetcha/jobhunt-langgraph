---
type: overview
tags: [jobhunt/overview, jobhunt/operations]
source: README.md, src/jobhunt/runner.py, config/settings.toml
milestone: M9
aliases: [A day, Daily flow, Typical day]
---

# A day with jobhunt

> **What happens between the 09:30 scheduled run and a reply in your inbox — and where you are needed.**

## The day, step by step

```mermaid
sequenceDiagram
    autonumber
    participant T as Windows task (09:30)
    participant R as Daily run
    participant G as Graphs
    participant Y as You
    participant M as Gmail
    T->>R: jobhunt run
    R->>G: discover → triage
    R->>G: continue stuck threads, start new ones (within caps)
    G-->>R: each thread pauses (questions / approve / handoff)
    R->>Y: Windows toast: N decisions wait
    Y->>G: console or CLI: answer, approve, reject
    Note over Y,G: live send only with "send it" + company name typed
    G->>M: (after a click) security code / thank-you mail read
    R->>G: tracker: new mail sorted and matched
    Y->>R: jobhunt progress: where each job stands
```

1. **09:30 — the run starts.** [[Runbook - scheduling|The scheduled task]] runs `scripts/jobhunt_daily.cmd`, which runs `jobhunt run` ([[Daily run]]). It fetches every board and feed, reads Naukri in your logged-in automation Chrome (started if needed), and triages what is new ([[Discover (graph)]], [[Triage (graph)]]).
2. **Applications start.** Threads that stopped on an error are continued; then the best-fitting qualified jobs get new threads within the day's caps (`[caps]`: 10 portal + 5 Naukri by default). Each thread tailors the résumé, reads the form (Greenhouse's API, or the page itself for Lever, Ashby, Workable…), answers what it can from your facts and past answers, fills the form in a browser and reads every field back. Then it **pauses** ([[Application (graph)]]).
3. **A notification** (`core/notify.py`, a Windows toast) says what waits for you; `state/run_status.json` records each step ([[Run status files]]).
4. **You decide.** In the [[Web console]] (or the [[cli]]) you see each packet: the résumé changes and their sources, every answer and where it came from, a screenshot of the filled form. You answer the few questions it could not, then approve or reject ([[Runbook - review and approve]]).
5. **A live application is sent** only when you tick "send it" and type the company name (or `jobhunt approve <#> --submit`). Naukri's questions, which appear only after Apply, are answered only from what you approved or confirmed; anything else stops before it is sent and comes back to you ([[Runbook - live submit]]).
6. **Replies arrive.** The tracker sorts them, ties each one to its application, and `jobhunt progress` shows where every job stands ([[Tracker (graph)]], [[Runbook - tracking replies]]).

## What never happens without you

- No submit from the daily run — it has no submit permission ([[Permission in context]]).
- No answer guessed for legal, salary or self-identification questions ([[Facts file]]).
- No captcha solved; such forms are handed to you ([[Hand-off]]).
- No retry of a click whose outcome is unknown — you are asked "did it go through?" ([[At most once]]).

See [[Safety model]] for the full list.

## Where the time goes

| Step | Default time limit (`[runner.step_minutes]`) |
|---|---|
| discover | 45 min |
| triage | 30 min |
| continue | 30 min |
| apply | 90 min |
| requests | 30 min |
| track | 15 min |

A step that fails or runs out of time is recorded and the next one runs.

## Related

- [[Daily run]]
- [[Web console]]
- [[Runbook - daily run]]
- [[Runbook - review and approve]]
- [[Runbook - scheduling]]
- [[Safety model]]
- [[What jobhunt is]]
- [[ADR-039-daily-runner]]
