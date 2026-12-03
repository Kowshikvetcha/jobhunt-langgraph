---
type: library
tags: [jobhunt/library, jobhunt/llm]
source: config/models.toml, src/jobhunt/core/models.py
milestone: M0
aliases: [OpenAI models, gpt-6-luna, gpt-6.2-sol, text-embedding-3-small]
---

# lib-openai-models

> **The OpenAI models behind jobhunt's four model roles, as set in `config/models.toml`: the only file where model names appear.**

## The roles

| Role | Model | USD per 1M tokens (in / out) | Rate limit | Options |
|---|---|---|---|---|
| `fast` | `openai:gpt-6-luna` | 0.10 / 0.50 | 2.0 req/s | timeout 60, max_retries 2 |
| `smart` | `openai:gpt-6.2-sol` | 2.00 / 10.00 | 1.0 req/s | timeout 120, max_retries 2 |
| `judge` | `openai:gpt-6.2-sol` | 2.00 / 10.00 | 1.0 req/s | timeout 120, max_retries 2 |
| `embeddings` | `openai:text-embedding-3-small` | 0.02 / 0 | none | `dims = 1536` |

Defaults were checked against OpenAI's model pages on 2026-11-29 ([[ADR-003-model-roles]]).

## Who asks for which role
- `fast`: triage fit assessment ([[triage-nodes]], [[triage-evaluation]]), answer proposals ([[answers-nodes]]), mail sorting (`[tracker] role`, [[tracker-nodes]]), the form agent (`[form_agent] role`, [[apply-form-agent]]), the JD-summary writer ([[playground-jd-summary]]).
- `smart`: the résumé rewrite ([[tailor-nodes]]).
- `judge`: triage second opinion, answer checks, tailor fact-check, JD-summary grounding.
- `embeddings`: the answer bank's vector index ([[answers-bank]], opened by [[apply-driver]]).

## How a role becomes a model
[[core-models]] parses the TOML into `RoleConfig`s; `ModelRegistry.chat(role)` calls `init_chat_model(model, **options)` with an `InMemoryRateLimiter` sized from `requests_per_second`, caches one object per role. `price_per_mtok` feeds [[core-budget]], which writes [[table-llm_usage]].

## Gotchas
- The judge can be another provider family on purpose (different blind spots): override it in the gitignored `data/models.toml` ([[data-folder]]).
- Embeddings are not counted in the daily LLM budget (cents per month).
- Vectors from different embedding models don't compare: the bank's namespace includes the model, and `jobhunt answers reindex` copies answers across ([[CLI reference#jobhunt answers reindex]]).
- `config/models.toml` describes `smart` as the form agent's model, but `[form_agent] role = "fast"` in `config/settings.toml`.

## Related
- [[config-models]]
- [[Model roles]]
- [[LLM budget]]
- [[lib-langchain-openai]]
- [[Ch06-models-judges-cost]]
- [[ADR-008-llm-budget]]
- [[Live tests]]
