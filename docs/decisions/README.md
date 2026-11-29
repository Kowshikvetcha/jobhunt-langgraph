# Decision records (ADRs)

Each file records one decision: the context, the options, what was chosen and
what it costs. They are written in the milestone where the decision is first
used. Template: [ADR-000](ADR-000-template.md).

| ADR | Decision | Milestone |
|---|---|---|
| [001](ADR-001-graph-api.md) | LangGraph **Graph API** (`StateGraph`), not the Functional API | M0 |
| [002](ADR-002-hybrid-workflow.md) | **Hybrid workflow**: deterministic graph + LLM nodes + one agent; no multi-agent supervisor | M0 |
| [003](ADR-003-model-roles.md) | **Model roles** (`fast`/`smart`/`judge`/`embeddings`) via `init_chat_model`; OpenAI by default | M0 |
| [004](ADR-004-own-environment.md) | **uv + project-owned Python + project-owned env vars** | M0 |
| [005](ADR-005-async-first.md) | **Async-first** nodes; browser work never inside `langgraph dev` | M0 |
| [006](ADR-006-personal-data.md) | **Public repo, private data**: gitignored `data/`, overrides, PII pre-commit guard | M0 |
| [007](ADR-007-tracing.md) | **LangSmith tracing only through an anonymizer** | M0 |
| [008](ADR-008-llm-budget.md) | **Daily LLM budget with a hard stop** | M0 |
| [009](ADR-009-sqlite.md) | **SQLite** for all local state; domain DB separate from checkpoints | M0 |
