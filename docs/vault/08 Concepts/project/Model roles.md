---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/llm]
source: src/jobhunt/core/models.py, config/models.toml
milestone: M0
aliases: [role, fast, smart, judge, embeddings, ModelRegistry]
---
# Model roles

> **In one sentence:** nodes ask for a named role — `fast`, `smart`, `judge`, `embeddings` — and config maps each role to a `provider:model` string, so no graph code names a model.

## Why it matters here
Swapping a model (or giving the judge a different provider family, which makes different mistakes) is a config edit, not a code change ([[ADR-003-model-roles]]).

## How jobhunt uses it
| Role | Used by |
|---|---|
| `fast` | triage `assess_fit`, answers proposals, tracker `sort_texts`, the form agent (`[form_agent] role`), `jd_summary` |
| `smart` | tailor `rewrite` |
| `judge` | triage `judge`, tailor `check`, answers `propose_and_check` check, `jd_summary` judge |
| `embeddings` | the [[Answer bank]]'s [[Embedding index]] |

- `ModelRegistry` in [[core-models]]: `chat(role)`, `achat(role)`, `embeddings()`, `config(role)`, `describe()`; `CHAT_ROLES = ("fast", "smart", "judge")`.
- Each role carries a price (for the [[LLM budget]]), `requests_per_second` and SDK options ([[config-models]]).

## The shape
```toml
[roles.judge]
model = "openai:gpt-6.2-sol"
price_per_mtok = { input = 2.00, output = 10.00 }
requests_per_second = 1.0
```

## Gotchas
- An unknown role raises `UnknownRole` naming `config/models.toml`.
- `config/models.toml` comments the `smart` role as used by "the form agent", but `[form_agent] role` defaults to `fast`.
- Run `pytest -m live` after switching a provider ([[Live tests]]).

## Learn more
[[Ch06-models-judges-cost]] · [[ADR-003-model-roles]]

## Related
[[init_chat_model]] · [[LLM-as-judge]] · [[LLM budget]] · [[config-models]] · [[lib-openai-models]]
