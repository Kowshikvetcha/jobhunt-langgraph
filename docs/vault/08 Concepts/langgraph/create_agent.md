---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/agents]
source: src/jobhunt/apply/form_agent.py, src/jobhunt/apply/nodes.py
milestone: M6c
aliases: [agent, langchain.agents.create_agent, form agent loop]
---
# create_agent

> **In one sentence:** LangChain v1's `create_agent(model, tools, ...)` builds a small LangGraph graph — a model node and a tools node in a loop — that runs until the model answers (here: calls the structured-output tool) or a limit stops it.

## Why it matters here
jobhunt is a workflow; exactly one step benefits from a model choosing its next action: reading a form whose labels code cannot pair with fields ([[Workflow vs agent]], [[ADR-033-form-agent-constrained-reader]]).

## How jobhunt uses it
- `form_agent.build(model, max_model_calls, max_tool_calls)` ([[apply-form-agent]]): tools `list_fields`, `field_text`, `reveal_form`; `response_format=ToolStrategy(FormReading)`; middleware; `context_schema=FormAgentContext`; `checkpointer=False`.
- `form_agent.read(page, base, model, allowed)` invokes it and runs `check_reading` on the answer.
- Called only from `_read_with_agent` inside the `read_form` node ([[apply-nodes]]) when code finds no fields or an unlabelled required field; role from `[form_agent] role` (default `fast`), budget-tracked.

## The shape
```python
agent = create_agent(model, tools=[list_fields, field_text, reveal_form],
    system_prompt=SYSTEM, response_format=ToolStrategy(FormReading),
    middleware=[ModelCallLimitMiddleware(run_limit=8, exit_behavior="end"),
                ToolCallLimitMiddleware(run_limit=20, exit_behavior="continue"),
                stay_on_site],
    context_schema=FormAgentContext, checkpointer=False, name="form_agent")
out = await agent.ainvoke({"messages": [HumanMessage(TASK)]}, context=ctx, durability="exit")
```

## Gotchas
- `checkpointer=False` keeps page text out of the application's checkpoints; the default (`None`) inherits the parent's (`test_spike_agent_in_node.py`).
- Needs `durability="exit"` inside a `"sync"` parent run ([[Durability]]).
- The limit middleware adds its own `AIMessage`: model calls are counted from messages with response metadata.

## Learn more
[[Ch14-agents]] · [[ADR-033-form-agent-constrained-reader]] · [[Test suite#test_form_agent.py]]

## Related
[[Tools and ToolRuntime]] · [[ToolStrategy]] · [[Agent middleware]] · [[Prompt injection defence]] · [[Form agent]] · [[lib-langchain]]
