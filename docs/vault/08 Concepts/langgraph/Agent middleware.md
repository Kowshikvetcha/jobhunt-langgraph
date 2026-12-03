---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/agents]
source: src/jobhunt/apply/form_agent.py
milestone: M6c
aliases: [middleware, wrap_tool_call, ModelCallLimitMiddleware, ToolCallLimitMiddleware, stay_on_site]
---
# Agent middleware

> **In one sentence:** middleware wraps an agent's model and tool calls with hooks — call limits, guards, human approval, summarisation — without changing the loop itself.

## Why it matters here
An agent reading a hostile page must stop if it wanders and must not follow the page off the posting's site, whatever the page told it.

## How jobhunt uses it
| Middleware ([[apply-form-agent]]) | Setting | Effect |
|---|---|---|
| `ModelCallLimitMiddleware(run_limit=8, exit_behavior="end")` | `[form_agent] max_model_calls` | loop stops, no structured answer → you apply ([[Hand-off]]) |
| `ToolCallLimitMiddleware(run_limit=20, exit_behavior="continue")` | `max_tool_calls` | further tool calls refused; model may still answer |
| `stay_on_site` (own `@wrap_tool_call`) | — | records every call; refuses all tools once the page left the site |

## The shape
```python
@wrap_tool_call
async def stay_on_site(request, handler):
    ctx: FormAgentContext = request.runtime.context
    ctx.trace.append(request.tool_call["name"])
    if not host_allowed(ctx.page.url, ctx.allowed):
        return ToolMessage(content="refused: the page left the posting's site",
                           tool_call_id=request.tool_call["id"], status="error")
    return await handler(request)
```

## Gotchas
- `wrap_tool_call` runs around **every** call, including calls to tools that do not exist — that is how the report knows the model asked for `type_text`.
- The limit middleware's note is an extra `AIMessage`; don't count it as a model call.
- Not the same as FastAPI middleware (`local_only` in [[web-app]], see [[Content Security Policy]]).

## Learn more
[[Ch14-agents]] · [[Test suite#test_form_agent.py]]

## Related
[[create_agent]] · [[Tools and ToolRuntime]] · [[Prompt injection defence]] · [[Form agent]]
