---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/agents]
source: src/jobhunt/apply/form_agent.py
milestone: M6c
aliases: [tool, "@tool", ToolRuntime, FormAgentContext, list_fields, field_text, reveal_form]
---
# Tools and ToolRuntime

> **In one sentence:** a `@tool` function is something a model may ask to call (it sees the name, docstring and arguments); a `runtime: ToolRuntime[Ctx]` parameter is injected by LangChain — never filled by the model — and gives the tool the run's context, state, store, config and `tool_call_id`.

## Why it matters here
The live browser page must reach the tools without being an argument the model controls. And what tools *exist* is the agent's whole capability: no tool can type, navigate or submit.

## How jobhunt uses it
| Tool ([[apply-form-agent]]) | Does | Cannot |
|---|---|---|
| `list_fields(runtime)` | lists fields (key, kind, label or "", options), or the page's "Apply" buttons | type, choose, navigate |
| `field_text(key, runtime)` | numbered text snippets around ONE field | anything but read |
| `reveal_form(button_id, runtime)` | clicks one listed "Apply" button, once, on the posting's site | run when fields are shown |

- `FormAgentContext` holds the page, allowed hosts, fields, and a **registry** of every snippet shown (`snippets[sid] = (key, text)`) that `check_reading` checks claims against.

## The shape
```python
@tool
async def field_text(key: str, runtime: ToolRuntime[FormAgentContext]) -> str:
    """Numbered text snippets around one field..."""
    ctx = runtime.context          # the page, and what we showed so far
    ...
    ctx.snippets[sid] = (key, text)
```

## Gotchas
- A call to a tool that does not exist (e.g. `type_text`) returns an error message and nothing happens (`test_a_tool_that_does_not_exist_cannot_be_called`).
- Everything a tool returns is page text written by someone else ([[Prompt injection defence]]).

## Learn more
[[Ch14-agents]] · [[ADR-033-form-agent-constrained-reader]]

## Related
[[create_agent]] · [[Agent middleware]] · [[ToolStrategy]] · [[Runtime context]] · [[Field key]]
