---
type: package
tags: [jobhunt/package, jobhunt/apply]
source: src/jobhunt/apply/__init__.py
milestone: M3
aliases: [apply, jobhunt.apply, application package]
---

# pkg-apply

> **The application graph and everything around it: one checkpointed thread per job attempt that pauses for your review and approval and can be resumed from another process.**

## Purpose

`jobhunt.apply` turns a triaged job into an application you approved (and, in a live thread with your explicit permission, into a submitted one). It holds the [[Application (graph)]], its driver, the form plan, the read-only form agent, the submit protocol and the per-ATS form fillers. `__init__.py` holds only the package docstring (M3; chapters 07 and 08).

## Modules

| Note | File | Role |
|---|---|---|
| [[apply-graph]] | `apply/graph.py` | nodes, edges, routers, `GRAPH_VERSION` |
| [[apply-state]] | `apply/state.py` | `ApplicationState`, `Decision`, `HandoffAnswer` |
| [[apply-nodes]] | `apply/nodes.py` | load_job, review, read_form, tailor, fill_form, prepare, approve, handoff, record |
| [[apply-submit]] | `apply/submit.py` | `submit` (at most once), Naukri apply, `check_sent` |
| [[apply-driver]] | `apply/driver.py` | start / decide / answer / continue / history / prune, leases |
| [[apply-form]] | `apply/form.py` | answers → fill plan; fill report → packet |
| [[apply-form-agent]] | `apply/form_agent.py` | the read-only form agent |
| [[pkg-apply-channels]] | `apply/channels/` | Greenhouse, portal and Naukri page code |

## How the pieces fit

```mermaid
flowchart LR
    CLI[cli / runner / console] --> D[apply-driver]
    D --> G[apply-graph]
    G --> N[apply-nodes]
    G --> S[apply-submit]
    G --> AG[answers subgraph]
    N --> TG[tailor subgraph]
    N --> FA[apply-form-agent]
    N --> F[apply-form]
    S --> F
    N --> CH[apply/channels]
    S --> CH
    D --> CP[(checkpoints.db)]
    D --> ST[(store.db)]
    N --> DB[(jobhunt.db)]
    S --> DB
```

## Milestones

M3 thread + approvals · M4 answers subgraph · M5 tailor · M6a dry-run fill (Greenhouse) · M6b live submit · M6c other ATS, form agent, hand-off · M7 Naukri · M9 queued console decisions · after M10: forms in your own Chrome.

## Design decisions

[[ADR-018-thread-per-attempt]] · [[ADR-019-applications-table-leases]] · [[ADR-020-approval-binding]] · [[ADR-029-greenhouse-dry-run-fill]] · [[ADR-030-live-submit-protocol]] · [[ADR-032-portal-forms-read-from-the-page]] · [[ADR-033-form-agent-constrained-reader]] · [[ADR-034-handoff-to-you]] · [[ADR-036-naukri-apply-after-approval]] · [[ADR-043-forms-in-your-chrome]]

## Concepts used

[[Interrupts]] · [[Checkpointer]] · [[Threads]] · [[Subgraphs]] · [[Joins]] · [[At most once]] · [[Approval packet hash]] · [[Hand-off]] · [[Dry run vs live]] · [[Application stages]]

## Tests

[[Test suite#test_application.py]] · [[Test suite#test_application_form.py]] · [[Test suite#test_submit_flow.py]] · [[Test suite#test_portal_flow.py]] · [[Test suite#test_naukri_flow.py]] · [[Test suite#test_form_agent.py]]

## Related

[[Application (graph)]] · [[pkg-answers]] · [[pkg-tailor]] · [[pkg-core]] · [[Runbook - review and approve]] · [[Runbook - live submit]] · [[Ch08-interrupts]] · [[Ch13-side-effects]] · [[Code MOC]]
