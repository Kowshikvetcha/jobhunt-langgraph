---
type: graph
tags: [jobhunt/graph, jobhunt/apply, jobhunt/agent]
source: src/jobhunt/apply/form_agent.py
milestone: M6c
aliases: [form reader agent, create_agent form reader]
---

# Form agent

> **The only agent in jobhunt: a boxed, read-only `create_agent` that reads a portal form the page reader could not finish, then returns a structured `FormReading` that code verifies.**

## Purpose

Some portal forms hide fields behind buttons or odd markup. Rather than a general browsing agent, a small tool-calling loop may *look* at the page, never type or click submit ([[ADR-033-form-agent-constrained-reader]], [[Workflow vs agent]]).

## Diagram

```mermaid
flowchart LR
    RF[read_form node] -- "page read incomplete" --> AG
    subgraph AG[create_agent]
        M[model] <--> T[tools: list_fields, field_text, reveal_form]
    end
    AG -- "FormReading" --> CR[check_reading]
    CR -- "ids verified" --> OK[read]
    CR -- "bad / none" --> HO[handoff or refused]
```

## Build

```python
create_agent(model, tools=[list_fields, field_text, reveal_form],
             system_prompt=SYSTEM, response_format=ToolStrategy(FormReading),
             middleware=[ModelCallLimitMiddleware(run_limit=8, exit_behavior="end"),
                         ToolCallLimitMiddleware(run_limit=20, exit_behavior="continue"),
                         stay_on_site],
             context_schema=FormAgentContext, checkpointer=False)
```

| Piece | Why |
|---|---|
| Three read-only tools | it can see, never act ([[Tools and ToolRuntime]]) |
| `ToolStrategy(FormReading)` | structured result via a tool call ([[ToolStrategy]]) |
| call limits 8 / 20 | bounded cost and time ([[Agent middleware]]) |
| `stay_on_site` | stops navigation off the employer's site ([[Prompt injection defence]]) |
| `checkpointer=False`, `durability="exit"` | the agent's steps are not part of the application thread |
| `check_reading` | every snippet id must exist on the page ([[Citations]]) |

## When it runs

Only when the portal reader returns `incomplete` and `[form_agent] enabled`; the model role is `[form_agent] role` (default `fast`) under the [[LLM budget]]. Outcomes: `read`, `handoff`, `refused`.

## Tests

[[Test suite#test_form_agent.py]] · [[Test suite#test_portal_flow.py]]; the agent-in-node spike is in [[Spikes]].

## ADRs and chapters

[[ADR-033-form-agent-constrained-reader]] · [[ADR-032-portal-forms-read-from-the-page]] · [[ADR-002-hybrid-workflow]] — [[Ch14-agents]]

## Related

- [[Application (graph)]]
- [[apply-form-agent]]
- [[create_agent]]
- [[Agent middleware]]
- [[Graphs MOC]]
- [[apply-channels-portal]]
