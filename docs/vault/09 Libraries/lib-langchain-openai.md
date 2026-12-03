---
type: library
tags: [jobhunt/library, jobhunt/llm]
source: pyproject.toml, uv.lock, config/models.toml
milestone: M0
aliases: [langchain-openai, langchain_openai, ChatOpenAI]
---

# lib-langchain-openai

> **LangChain's OpenAI integration: the package `init_chat_model("openai:...")` and `init_embeddings("openai:...")` load behind the scenes. jobhunt never imports it by name.**

## Version
- `langchain-openai>=1.0` (runtime); locked **1.8.5**.
- Brings the official `openai` SDK (locked 3.60.0) and `tiktoken` (0.14.0).

## Why it was chosen
- [[ADR-003-model-roles]]: the default provider for every role is OpenAI (checked against OpenAI's model pages on 2026-11-29). Because nodes only see `BaseChatModel`, this is the *only* provider package installed; switching a role means editing `config/models.toml` (or the gitignored override) and `uv add langchain-<provider>`.

## Where it is used
- Indirectly by [[core-models]]: `init_chat_model("openai:gpt-6-luna", timeout=..., max_retries=..., rate_limiter=...)` and `init_embeddings("openai:text-embedding-3-small")`.
- [[cli]] (`jobhunt doctor`): `PROVIDER_PACKAGES` maps provider `openai` to module `langchain_openai` and key `OPENAI_API_KEY`; a missing package prints a `uv add` hint ([[CLI reference#jobhunt doctor]]).
- The models themselves: [[lib-openai-models]].

## Key behaviour relied on
- The OpenAI SDK retries 429 and 5xx itself (`max_retries` in `[roles.X.options]`) and honours `Retry-After`. LLM nodes therefore retry only `NodeTimeoutError` in their `RetryPolicy`, one retry layer per failure kind ([[Ch06-models-judges-cost]]).
- Responses report `usage_metadata`, which [[core-budget]] prices; [[Test suite#test_live_models.py]] asserts it is present.
- OpenAI caches long prompt prefixes automatically, so prompts put the identical profile first.

## Gotchas
- `OPENAI_*` variables inherited from the machine are removed unless `.env` sets them ([[Env isolation]], [[env-file]]).
- Read-only commands that open the application graph still need `OPENAI_API_KEY`: opening the Store builds the embeddings client ([[Store database]]).

## Related
- [[lib-openai-models]]
- [[lib-langchain]]
- [[config-models]]
- [[init_chat_model]]
- [[Live tests]]
- [[ADR-003-model-roles]]
