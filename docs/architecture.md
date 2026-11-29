# Architecture

Target design (built milestone by milestone; status column shows what exists).
Decisions behind it: [docs/decisions](decisions/README.md).

## Graphs

| Graph | Thread | Purpose | Status |
|---|---|---|---|
| `jd_summary` (playground) | none | Learning graph: summarize a JD, judge loop | ✅ M0 |
| `discover` | one per run | Fan out over ATS boards and feeds, normalize, dedupe, persist; per-source health | M1 |
| `triage` | one per run | Rule gates → LLM fit (structured) → judge on borderline → verdict | M2 |
| `application` | **one per job attempt** (`job:<id>:<n>`) | review → tailor ∥ answers → prepare (dry run) → **approve** → submit + confirm → record | M3–M7 |
| `tailor` (subgraph) | in application | rewrite → judge fact-check → loop ≤ 2 → PDF | M5 |
| `answers` (subgraph) | in application | rules → answer bank (Store) → LLM proposal → judge → one batched question to you | M4 |
| `form_agent` | inside a node, stateless | `create_agent` mapping unknown form fields to approved answer keys; no submit tool | M6c |
| `tracker` | one per run | Gmail → classify → match to job → outcomes | M8 |

The daily runner is plain Python that invokes these graphs with their own
thread ids. Per-job threads must be top-level, because an interrupt inside a
subgraph pauses the whole parent thread.

## Layers

```mermaid
flowchart TB
    subgraph Interfaces
        CLI[CLI - Typer]
        WEB[Web console - FastAPI/HTMX - M9]
        STUDIO[LangGraph Studio - langgraph dev]
    end
    subgraph Graphs
        G[discover / triage / application / tracker]
    end
    subgraph Core["core/ (M0)"]
        CTX[AppContext + Services]
        MOD[ModelRegistry - roles]
        BUD[BudgetTracker]
        ENV[env isolation]
        TRC[tracing + anonymizer]
        PII[pii]
    end
    subgraph Storage["state/ (SQLite)"]
        DOM[(jobhunt.db - domain)]
        CK[(checkpoints.db - M3)]
        ST[(store.db - M4)]
    end
    CLI --> G
    WEB --> G
    STUDIO --> G
    G --> CTX
    CTX --> MOD & BUD
    BUD --> DOM
    G -.-> CK & ST
```

## Where things live

| Path | Contents |
|---|---|
| `config/` | Public, neutral settings and model roles |
| `data/` (gitignored) | Personal profile, résumé, preferences, private values |
| `samples/` | Synthetic data for tests, demos, Studio |
| `state/` (gitignored) | SQLite databases and generated artifacts |
| `src/jobhunt/core/` | settings, env isolation, models, budget, DB, tracing, PII |
| `src/jobhunt/playground/` | learning graphs (`jd_summary`, `loop_probe`) |
| `scripts/` | `pii_guard.py` (pre-commit), `spikes/` (M0 Windows checks) |
| `docs/learn/` | concept chapters; `docs/decisions/` ADRs; `docs/graphs/` generated diagrams |
