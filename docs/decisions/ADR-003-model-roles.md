# ADR-003: Model roles resolved through `init_chat_model`

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0

## Context
The project must be **model-agnostic**: different steps need different kinds of
model (a cheap one for hundreds of classifications, a strong writer, an
independent judge/evaluator, an embedding model), and providers will be swapped
and compared over time. Hard-coding `ChatOpenAI(...)` in nodes would tie every
node to one provider.

## Options considered
1. **Provider classes in nodes** (`ChatOpenAI`, `ChatAnthropic`) — simple, but every switch is a code change.
2. **`init_chat_model("provider:model")` behind named roles** — one config file
   decides; every node uses the provider-neutral `BaseChatModel` interface.
3. **`init_chat_model(configurable_fields=...)`** — switch models per run via
   `config["configurable"]`. Powerful, but the docs recommend runtime context
   (not configurable) for per-run dependencies, and it hides which model ran.

## Decision
Option 2. `config/models.toml` maps roles to `provider:model` strings, prices and
rate limits; `data/models.toml` (gitignored) can override per machine.
`ModelRegistry` builds and caches one model per role and is passed to nodes in
the runtime context. Roles: `fast`, `smart`, `judge`, `embeddings`.
Defaults: OpenAI (`gpt-6-luna`, `gpt-6.2-sol`, `text-embedding-3-small`),
checked against OpenAI's model pages on 2026-11-29.

## Consequences
- Switching provider for a role = edit config + `uv add langchain-<provider>`;
  `uv run pytest -m live` proves the switch.
- The judge can be a *different provider* from the writer, which reduces shared blind spots.
- Non-LLM models (e.g. a trained classifier) can still be used: a node is just a function.
- No non-default `temperature` in config by default: some current models reject it.
- Tests inject fakes per role (`ModelRegistry(configs, overrides=...)`).

## Links
- https://docs.langchain.com/oss/python/langchain/models
- `config/models.toml`, `src/jobhunt/core/models.py`, `tests/test_live_models.py`
