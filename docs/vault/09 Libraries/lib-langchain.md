---
type: library
tags: [jobhunt/library, jobhunt/llm]
source: pyproject.toml, uv.lock
milestone: M0
aliases: [langchain, langchain-core, LangChain]
---

# lib-langchain

> **The provider-neutral model layer (`init_chat_model`, `BaseChatModel`) and the agent builder (`create_agent` + middleware); `langchain-core` underneath supplies messages, callbacks and tracing hooks.**

## Version
- `langchain>=1.5,<1.6` (runtime); locked **1.5.2**.
- `langchain-core` is not declared but imported directly in many modules; locked **1.8.5** (via langchain and langgraph).

## Why it was chosen
- [[ADR-003-model-roles]]: nodes ask for a role; `init_chat_model("provider:model")` returns the same `BaseChatModel` for any provider, so graph code never imports a provider package.
- [[ADR-033-form-agent-constrained-reader]]: `create_agent` with a structured answer and limit middleware for the one agentic step.
- [[ADR-008-llm-budget]]: token counting through `get_usage_metadata_callback()`.

## Where it is used
| Module | What it uses |
|---|---|
| [[core-models]] | `init_chat_model`, `init_embeddings`, `InMemoryRateLimiter`, `BaseChatModel`, `Embeddings` |
| [[apply-form-agent]] | `create_agent`, `ToolStrategy(FormReading)`, `@tool`, `ToolRuntime`, `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, `@wrap_tool_call` |
| [[core-budget]] | `get_usage_metadata_callback`, `UsageMetadataCallbackHandler` |
| [[core-tracing]] | `tracing_v2_enabled` (langchain-core) |
| [[triage-prompts]], [[tracker-prompts]], [[tailor-prompts]], [[answers-prompts]], [[playground-jd-summary]] | `SystemMessage` / `HumanMessage` |
| [[tailor-nodes]] | `OutputParserException` (a malformed draft is caught, not crashed on) |
| `tests/fakes.py` | `GenericFakeChatModel` subclass that accepts `bind_tools` |

Every LLM node calls `(await models.achat(role)).with_structured_output(Schema)` then `ainvoke`.

## Gotchas
- `with_structured_output` is built on `bind_tools`: the test fake must implement `bind_tools` and queue tool-call-shaped `AIMessage`s ([[Test fakes and fixtures]]).
- `create_agent(checkpointer=None)` inherits the parent's checkpointer; the form agent uses `checkpointer=False` so page text never lands in the application thread (M0 spike, [[Test suite#test_spike_agent_in_node.py]]).
- Building a provider client reads TLS files: async nodes use `achat()` (worker thread), or `langgraph dev` flags blocking I/O ([[Ch01-langgraph-mental-model]]).
- No non-default `temperature` in config: some current models reject it ([[ADR-003-model-roles]]).

## Related
- [[init_chat_model]]
- [[create_agent]]
- [[Agent middleware]]
- [[Structured output]]
- [[Model roles]]
- [[lib-langchain-openai]]
- [[lib-langgraph]]
- [[Ch05-llm-nodes]]
- [[Ch14-agents]]
