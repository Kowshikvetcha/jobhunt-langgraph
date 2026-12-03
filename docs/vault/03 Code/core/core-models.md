---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/llm]
source: src/jobhunt/core/models.py
milestone: M0
aliases: [core/models.py, jobhunt.core.models, ModelRegistry, RoleConfig, Price]
---

# core/models.py

> **`ModelRegistry`: a role name (`fast`, `smart`, `judge`, `embeddings`) becomes a LangChain chat model or embeddings object, built once from `models.toml` with `init_chat_model`.**

## Purpose

Nodes never name a provider or a model. They ask for a **role**, and this registry builds the model behind it from config, with the role's price and an optional client-side rate limiter. Because `init_chat_model("provider:model")` returns the provider-neutral `BaseChatModel`, everything a node does (`ainvoke`, `with_structured_output`, `bind_tools`) works whatever provider the config names ([[ADR-003-model-roles]]).

## Where it sits

- **Built by:** [[core-services]] (`ModelRegistry(parse_models_config(settings.models_raw))`).
- **Used by:** every LLM node through `services.models.achat(role)` ([[triage-nodes]], [[answers-nodes]], [[tailor-nodes]], [[tracker-nodes]], [[apply-form-agent]], [[playground-jd-summary]]); the answer bank's Store uses `embeddings()` ([[apply-driver]] `open_store`); [[core-budget]] uses `Price`; [[cli]] `doctor` uses `describe()`; [[evals-harness]] records `config(role).model`.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `CHAT_ROLES` | const | `("fast", "smart", "judge")` |
| `Price` | frozen dataclass | USD per 1M input/output tokens; `cost(in, out)` |
| `RoleConfig` | frozen dataclass | `role`, `model` ("provider:model"), `price`, `requests_per_second`, `options`, `dims` (embeddings); `provider` property |
| `UnknownRole` | exception | a role missing from `models.toml` |
| `parse_models_config(raw)` | function | `[roles.*]` + `[embeddings]` → `{role: RoleConfig}`; a role without `model` is an error |
| `ModelRegistry` | class | builds and caches one model per role; `overrides=` injects fakes |
| `.from_raw(raw)` | classmethod | parse + construct |
| `.config(role)` | method | the `RoleConfig`, or `UnknownRole` |
| `.chat(role)` | method | `init_chat_model(model, **options)`, plus an `InMemoryRateLimiter` if `requests_per_second` is set |
| `.achat(role)` | async method | the first build of a role runs in a worker thread |
| `.embeddings(role="embeddings")` | method | `init_embeddings(model, **options)` |
| `.describe()` | method | every `RoleConfig`, sorted (for `doctor`) |

## How it works

`chat(role)` checks the cache first; tests pre-fill it through `overrides`, so a fake model is returned without any provider package. On a miss it imports `langchain.chat_models.init_chat_model` lazily, adds the role's rate limiter, builds the model and caches it. `achat` exists because building a provider client reads TLS certificate files: on the event loop that is blocking I/O.

## Design decisions

- [[ADR-003-model-roles]] — roles resolved through `init_chat_model`; config decides the provider.
- [[ADR-005-async-first]] — blocking builds go to `asyncio.to_thread`.
- [[ADR-008-llm-budget]] — each role carries its price for the budget.

## Concepts used

[[Model roles]] · [[init_chat_model]] · [[Dependency injection]] · [[LLM budget]] · [[Structured output]]

## Libraries

[[lib-langchain]] (`init_chat_model`, `init_embeddings`, `InMemoryRateLimiter`) · [[lib-langchain-openai]] (the default provider) · [[lib-openai-models]]

## Config and data

[[config-models]] (`[roles.fast]`, `[roles.smart]`, `[roles.judge]`, `[embeddings]`: model, `price_per_mtok`, `requests_per_second`, `options`, `dims`), overridable in `data/models.toml`.

## Tests

- [[Test suite#test_core.py]] — every role defined, an injected model returned, an unknown role refused, `Price.cost`.
- [[Test suite#test_live_models.py]] — one real call per role (`pytest -m live`, [[Live tests]]).

## Gotchas

- **One token bucket per role** (LEARN): the `InMemoryRateLimiter` is shared by every call of that role, so a fan-out over 200 jobs cannot burst past the provider's limit.
- **Blocking I/O in async nodes** (LEARN): `langgraph dev` reports a provider client built on the event loop as an error; async nodes use `await models.achat(role)`.
- No `temperature` is set by default: some current models reject non-default values ([[ADR-003-model-roles]]).
- Embedding calls are not priced by the budget ([[Ch09-store-memory]]).

## Related

- [[core-budget]]
- [[core-services]]
- [[config-models]]
- [[Model roles]]
- [[init_chat_model]]
- [[Ch06-models-judges-cost]]
- [[pkg-core]]
