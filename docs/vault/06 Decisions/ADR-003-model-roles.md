---
type: adr
tags: [jobhunt/adr, jobhunt/foundations]
source: docs/decisions/ADR-003-model-roles.md
milestone: M0
aliases: [ADR-003, "ADR 003", Model roles decision]
---

# ADR-003: Model roles resolved through `init_chat_model`

> **Nodes ask for a role (`fast`, `smart`, `judge`, `embeddings`); `config/models.toml` maps each role to a `provider:model` string; `ModelRegistry` builds one model per role and reaches nodes through the runtime context.**

## Status
Accepted · **M0** · 2026-11-29

## Context
- The project must stay **model-agnostic**: cheap models for hundreds of classifications, a strong writer, an independent judge, an embedding model — and providers will be swapped and compared.
- Hard-coding `ChatOpenAI(...)` in nodes would tie every node to one provider.

## Decision
- **Option 2:** `init_chat_model("provider:model")` behind named roles.
- `config/models.toml` holds roles → model strings, prices and rate limits; gitignored `data/models.toml` may override per machine.
- `ModelRegistry` builds and caches one model per role; it is passed to nodes in the runtime context.
- Defaults are OpenAI: `gpt-6-luna` for `fast`, `gpt-6.2-sol` for `smart` and `judge`, `text-embedding-3-small` for `embeddings` (checked against OpenAI's model pages on 2026-11-29; `config/models.toml` still says so).

## Alternatives considered
| Option | Verdict |
|---|---|
| Provider classes in nodes (`ChatOpenAI`, `ChatAnthropic`) | simple, but every switch is a code change |
| **`init_chat_model` behind named roles** (chosen) | one config file decides; nodes use the neutral `BaseChatModel` interface |
| `init_chat_model(configurable_fields=...)` | per-run switching via `config["configurable"]`; the docs prefer runtime context for per-run dependencies, and it hides which model ran |

## Consequences / trade-offs
- Switching a role's provider = edit config + `uv add langchain-<provider>`; `uv run pytest -m live` proves the switch.
- The judge can come from a different provider than the writer, reducing shared blind spots.
- A non-LLM model (a trained classifier) still fits: a node is just a function.
- No non-default `temperature` in config: some current models reject it.
- Tests inject fakes per role: `ModelRegistry(configs, overrides=...)`.

## Where in the code
- [[core-models]] — `ModelRegistry`, `achat(role)`, per-role rate limiters
- [[core-context]] — `AppContext`, `get_services()`
- [[core-services]] — where the registry is assembled
- [[config-models]] — the role table
- [[Test suite#test_live_models.py]] — one real call per role

## Concepts
- [[Model roles]] — the idea itself
- [[init_chat_model]] — the LangChain factory
- [[Runtime context]] · [[Dependency injection]] — how nodes receive models

## Related ADRs
- [[ADR-008-llm-budget]] — prices per role feed the budget
- [[ADR-005-async-first]] — `achat` builds clients in a worker thread
- [[ADR-014-rules-first-llm-facts]] — `fast` + `judge` in triage

## Related
- [[Decisions MOC]]
- [[Ch06-models-judges-cost]]
- [[lib-langchain]]
- [[lib-langchain-openai]]
- [[lib-openai-models]]
