---
type: moc
tags: [jobhunt/moc]
aliases: [Start here, Index, jobhunt vault]
---

# jobhunt — the vault

> **Everything about jobhunt in one place:** what it does, how every graph, module, table and setting works, why each decision was made, and the LangGraph concepts it teaches.

`jobhunt` finds job postings on company career boards and Naukri, decides which ones fit, tailors the résumé, answers the application form and fills it in a real browser, sends it **only after a human approves it**, and follows the replies in Gmail. It is built on LangGraph as a learning and portfolio project: mostly a deterministic workflow, LLM nodes where judgment helps, one tightly boxed agent, and a human wherever a guess could cost something.

New here? Read [[How to use this vault]] first (2 minutes).

## The map

```mermaid
flowchart LR
    H((Home)) --> O[01 Overview]
    H --> G[02 Graphs]
    H --> C[03 Code]
    H --> S[04 Data and storage]
    H --> OP[05 Operations]
    H --> D[06 Decisions]
    H --> L[07 Learn]
    H --> K[08 Concepts]
    H --> LB[09 Libraries]
    H --> T[10 Testing and tooling]
    G --> C
    C --> K
    D --> C
    L --> K
    C --> S
```

| Area | Start note | What you find there |
|---|---|---|
| 01 Overview | [[What jobhunt is]] | the product, a day with it, architecture, milestones, numbers, safety and privacy |
| 02 Graphs | [[Graphs MOC]] | every LangGraph graph: diagram, state, nodes, edges, pauses, how it runs |
| 03 Code | [[Code MOC]] | one note per Python module, grouped by package |
| 04 Data and storage | [[Storage MOC]] | the SQLite databases, every table, every config and data file |
| 05 Operations | [[Operations MOC]] | every CLI command and step-by-step runbooks |
| 06 Decisions | [[Decisions MOC]] | the 44 ADRs: what was decided, the alternatives, the trade-offs |
| 07 Learn | [[Learn MOC]] | the 18 learning chapters and the [[Glossary]] |
| 08 Concepts | [[Concepts MOC]] | LangGraph/LangChain concepts and the project's own ideas, each tied to code |
| 09 Libraries | [[Libraries MOC]] | every dependency: why it was chosen and where it is used |
| 10 Testing and tooling | [[Test suite]] | every test file, fakes, live tests, the PII guard, scripts, spikes |

## Paths through the vault

**Understand the system in 15 minutes**
[[What jobhunt is]] → [[A day with jobhunt]] → [[System architecture]] → [[Graphs MOC]] → [[Safety model]]

**Follow one job through the code**
[[Code walkthrough summary]] → [[Discover (graph)]] → [[Triage (graph)]] → [[Application (graph)]] → [[Answers (subgraph)]] → [[Tailor (subgraph)]] → [[Form agent]] → [[Tracker (graph)]]

**Learn LangGraph with this repo**
[[Learn MOC]] → [[Ch01-langgraph-mental-model]] → [[StateGraph]] → [[Send fan-out]] → [[Checkpointer]] → [[Interrupts]] → [[Store]] → [[Subgraphs]] → [[create_agent]]

**Know why it is built this way**
[[Decisions MOC]] → [[ADR-002-hybrid-workflow]] → [[ADR-014-rules-first-llm-facts]] → [[ADR-018-thread-per-attempt]] → [[ADR-030-live-submit-protocol]] → [[ADR-033-form-agent-constrained-reader]]

**Run it**
[[Runbook - first-time setup]] → [[Runbook - daily run]] → [[Runbook - review and approve]] → [[Runbook - live submit]] → [[CLI reference]]

**Change something**
[[Where to change things]] → [[Code MOC]] → [[config-settings]] → [[Test suite]]

**Explain it in an interview**
[[Explaining the project]] → [[By the numbers]] → [[Milestones and timeline]]

## The four graphs at a glance

```mermaid
flowchart LR
    D["discover<br/>Send fan-out over ~115 sources"] --> T["triage<br/>rules → LLM facts → code verdict → judge"]
    T --> A["application threads<br/>one per job, checkpointed, pauses for you"]
    A --> TR["tracker<br/>Gmail → rules → batched LLM sort → code match"]
```

- [[Discover (graph)]] — fetch every board and feed in parallel; read Naukri in your Chrome.
- [[Triage (graph)]] — cheap rules first, LLM extracts facts, code decides, a judge for the borderline band.
- [[Application (graph)]] — one thread per job: tailor ∥ read form → answers → fill → **approve** ⏸ → submit at most once.
- [[Tracker (graph)]] — sort replies from Gmail and move each job's stage forward.

They never call each other; they share the [[Domain database]]. The [[Daily run]] calls them in order and never submits; the [[Web console]] and the [[cli]] answer every pause.

## Status

All ten milestones (M0–M10) are built; the project has had live applications, each sent only after a human approval. See [[Milestones and timeline]].
