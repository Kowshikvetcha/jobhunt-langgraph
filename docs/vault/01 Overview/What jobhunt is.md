---
type: overview
tags: [jobhunt/overview]
source: README.md, docs/architecture.md
aliases: [About jobhunt, jobhunt, Project overview]
---

# What jobhunt is

> **A job-application pipeline rebuilt on LangGraph: it finds postings, decides which fit, tailors the résumé, fills the form in a real browser, sends only after a human approves, and follows the replies in Gmail.**

## In one paragraph

`jobhunt` started as a working, rules-only Python script. It had three limits: failures were silent (a board that was down looked like "no jobs"), steps could not run in parallel safely, and it could not pause for a human and pick up days later. The rebuild uses LangGraph primitives for exactly those three things — `Send` fan-out with per-node policies, checkpointed threads with `interrupt()` — and documents every concept, library and decision next to the code. It is a **learning and portfolio project** for the owner, an ML engineer learning LangGraph.

## What it does, end to end

| Step | Graph | What happens |
|---|---|---|
| Find | [[Discover (graph)]] | ~115 ATS boards and remote feeds fetched in parallel; Naukri read in your logged-in Chrome |
| Filter | [[Triage (graph)]] | free regex gates first, then an LLM extracts fit facts, code computes the verdict, a judge sees only the borderline band |
| Prepare | [[Application (graph)]] | one checkpointed thread per job: [[Tailor (subgraph)]] rewrites the résumé, [[Answers (subgraph)]] answers the form, `fill_form` fills it in a browser and reads every field back |
| Decide | you, via [[cli]] or [[Web console]] | the thread pauses; you approve the exact packet you saw (bound to its hash) |
| Send | `submit` node | at most once, only with your explicit permission |
| Follow | [[Tracker (graph)]] | Gmail replies sorted (confirmation, assessment, interview, offer, rejection) and tied to the application |

The [[Daily run]] calls these graphs in order every morning and **never submits**.

## Design stance

- **Mostly a workflow, not an agent** — the steps are fixed and auditable; LLMs are nodes that do narrow jobs ([[Workflow vs agent]], [[ADR-002-hybrid-workflow]]).
- **Exactly one agent** — the [[Form agent]], which can only *read* a form ([[ADR-033-form-agent-constrained-reader]]).
- **A human wherever a guess could cost something** — approvals, unknown questions, unconfirmed submits, captchas ([[Safety model]]).
- **Public repo, private data** — personal data never enters git, traces are anonymised ([[Privacy model]]).
- **Model-agnostic** — nodes ask for a role (`fast`, `smart`, `judge`, `embeddings`), never a model name ([[Model roles]]).

## Status

All ten milestones (M0–M10) are built, plus a "going live" round of fixes after the first live day (2026-12-01): live applications were sent, each only after a human approval and confirmed. See [[Milestones and timeline]] and [[By the numbers]].

## Where to go next

- How the parts fit: [[System architecture]]
- What a day looks like: [[A day with jobhunt]]
- One job through the code: [[Code walkthrough summary]]
- Run it: [[Runbook - first-time setup]]
- Learn LangGraph from it: [[Learn MOC]]

## Related

- [[Home]]
- [[System architecture]]
- [[A day with jobhunt]]
- [[Graphs MOC]]
- [[Safety model]]
- [[Privacy model]]
- [[Tech stack]]
- [[Explaining the project]]
