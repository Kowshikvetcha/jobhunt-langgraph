---
type: moc
tags: [jobhunt/moc, jobhunt/operations]
source: README.md, docs/
milestone: M9
aliases: [Operations, Runbooks]
---

# Operations MOC

> **How to install, run, operate and fix jobhunt day to day.** Start with first-time setup; the daily loop is run → review → approve.

## Reference

| Note | Use it for |
|---|---|
| [[CLI reference]] | every command and option |
| [[Where to change things]] | which file to edit for a given change |

## Runbooks

| Runbook | When |
|---|---|
| [[Runbook - first-time setup]] | a fresh clone |
| [[Runbook - Gmail login]] | connecting Gmail (codes, receipts, tracking) |
| [[Runbook - daily run]] | the morning run, by hand or scheduled |
| [[Runbook - scheduling]] | installing the Windows task |
| [[Runbook - console]] | working from the browser |
| [[Runbook - review and approve]] | answering pauses in a thread |
| [[Runbook - live submit]] | actually sending an application |
| [[Runbook - tracking replies]] | sorting mail into progress stages |
| [[Runbook - evaluations]] | measuring the LLM steps |
| [[Runbook - Studio and debugging]] | looking inside graphs |
| [[Runbook - troubleshooting]] | when something fails |

## The usual day

```mermaid
flowchart LR
    R[jobhunt run] --> P[pending / console]
    P --> A[answer / review]
    A --> AP[approve]
    AP -- "dry run" --> D[done]
    AP -- "--submit, company typed" --> S[live submit]
    S --> T[track replies]
```

## Related

- [[Safety model]]
- [[A day with jobhunt]]
- [[Daily run]]
- [[Web console]]
- [[config-settings]]
- [[Graphs MOC]]
