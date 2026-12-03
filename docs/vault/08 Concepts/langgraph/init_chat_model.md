---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/llm]
source: src/jobhunt/core/models.py, config/models.toml
milestone: M0
aliases: [init_embeddings, provider:model, BaseChatModel, InMemoryRateLimiter]
---
# init_chat_model

> **In one sentence:** `init_chat_model("provider:model", **options)` returns a `BaseChatModel` with the same interface whichever provider you name, so graph code never imports a provider package.

## Why it matters here
Nodes ask for a role, never a model; switching a role to another provider is a config edit plus installing that LangChain package ([[Model roles]], [[ADR-003-model-roles]]).

## How jobhunt uses it
- `ModelRegistry.chat(role)` in [[core-models]] calls `init_chat_model(cfg.model, **cfg.options)`, adding a per-role `InMemoryRateLimiter` when `requests_per_second` is set; models are cached per role.
- `ModelRegistry.achat(role)` builds the first instance in a worker thread (reading TLS certificates is blocking I/O).
- `ModelRegistry.embeddings()` uses `init_embeddings` for the `embeddings` role.
- Role → model strings and options (`timeout`, `max_retries`) live in [[config-models]], overridable in a private `data/models.toml`.

## The shape
```python
kwargs = dict(cfg.options)
if cfg.requests_per_second:
    kwargs["rate_limiter"] = InMemoryRateLimiter(
        requests_per_second=cfg.requests_per_second, check_every_n_seconds=0.1,
        max_bucket_size=max(1, int(cfg.requests_per_second)))
self._cache[role] = init_chat_model(cfg.model, **kwargs)
```

## Gotchas
- Check the budget before building a client: creating an OpenAI client with no key fails at once.
- `max_retries` in options means the SDK retries 429/5xx; the graph does not retry them again ([[RetryPolicy]]).

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch06-models-judges-cost]]

## Related
[[Model roles]] · [[LLM budget]] · [[Structured output]] · [[lib-langchain]] · [[lib-openai-models]]
