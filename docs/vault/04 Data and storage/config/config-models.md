---
type: config
tags: [jobhunt/config, jobhunt/llm]
source: config/models.toml, src/jobhunt/core/models.py
milestone: M0
aliases: [models.toml, config/models.toml, model roles config]
---

# config-models

> **`config/models.toml` — the only place model names appear. Nodes ask for a role (`fast`, `smart`, `judge`, `embeddings`), never a model.**

## Loading

`load_settings()` reads `config/models.toml` + optional gitignored `data/models.toml` (deep-merged) into
`models_raw`; `parse_models_config()` in [[core-models]] turns it into `RoleConfig`s; `ModelRegistry` builds
LangChain chat models with `init_chat_model(model, **options)` ([[init_chat_model]]) and embeddings with
`init_embeddings`. Switching provider = edit this file (or `data/models.toml`) + install the provider package ([[ADR-003-model-roles]]).

## Keys per role

| Key | Meaning |
|---|---|
| `model` | `provider:model` string, e.g. `openai:...`, `anthropic:...` (required) |
| `price_per_mtok = {input, output}` | USD per 1M tokens → cost in [[table-llm_usage]] ([[ADR-008-llm-budget]]) |
| `requests_per_second` | client-side limit via `InMemoryRateLimiter` |
| `[roles.X.options]` | passed verbatim to `init_chat_model` (`timeout`, `max_retries`, ...) |
| `dims` | embeddings only: vector size for the [[Store database]] index |

## The roles (defaults)

| Role | Used for | Default model family |
|---|---|---|
| `fast` | job-fit scoring, mail sorting, answer proposals, the form agent (`[form_agent] role`) | cheap OpenAI model, 2 rps, timeout 60 |
| `smart` | résumé rewriting | stronger OpenAI model, 1 rps, timeout 120 |
| `judge` | fact-checks, grounding checks, borderline second opinions ([[LLM-as-judge]]) | same as `smart` by default; can be another provider |
| `embeddings` (`[embeddings]`) | answer bank semantic search | `openai:text-embedding-3-small`, 1536 dims |

The exact model ids and prices are in the file (checked against the provider's pages at the date in its header);
see [[lib-openai-models]].

## Who reads it

[[core-services]] (prices → `BudgetTracker`, `ModelRegistry`), [[apply-driver]] (embedding dims), [[answers-nodes]]
(namespace from the embeddings model), [[evals-harness]] (model names recorded with each eval run), [[cli]] (`doctor`, `hello`).

## Related

- [[Model roles]]
- [[core-models]]
- [[ADR-003-model-roles]]
- [[lib-openai-models]]
- [[lib-langchain-openai]]
- [[config-settings]]
- [[Ch06-models-judges-cost]]
