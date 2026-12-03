---
type: adr
tags: [jobhunt/adr, jobhunt/browser, jobhunt/agent]
source: docs/decisions/ADR-033-form-agent-constrained-reader.md
milestone: M6c
aliases: [ADR-033, "ADR 033", Form agent decision]
---

# ADR-033: The form agent reads forms; it never fills them

> **A `create_agent` reader with read-only tools, answering only with field keys and snippet ids (`ToolStrategy(FormReading)`); every claim checked in code; call limits and an on-site guard; code fills by key afterwards.**

## Status
Accepted · **M6c** · 2026-11-30

## Context
- Some forms can't be read by code ([[ADR-032-portal-forms-read-from-the-page]]): questions in sibling `<div>`s, forms behind one of several "Apply" buttons. [[ADR-002-hybrid-workflow]] reserved the project's one agent for this.
- The plan sketched a **mapper** with fill tools. Two problems: **order** (answers need questions first, so a mapper after answering couldn't ask a new question) and **risk** (fill tools let a model that believes the page put your data where the page chooses).

## Decision
- **Option 2, a reader.** Runs only when code's reading is incomplete (no fields, or a required field without a name).
- Tools: `list_fields`, `field_text(key)`, `reveal_form(button_id)`; the live page comes through `ToolRuntime` context, never as an argument.
- `response_format=ToolStrategy(FormReading)`: field keys, **snippet ids** for labels, a `required` flag, or `needs_human` with a fixed blocker. No free text.
- `check_reading` accepts a label only from snippets a tool showed for that very field; unknown keys rejected; `required` can only be raised.
- Middleware: `ModelCallLimitMiddleware` (end), `ToolCallLimitMiddleware` (continue), `stay_on_site` (`wrap_tool_call`: records every call, refuses all off the posting's site).
- `checkpointer=False`, `durability="exit"`; budget under `[form_agent] role` (default `fast`). Budget, a call limit, an off-site page or a required field left unnamed → hand-off.
- The reading (source "form agent", tool calls, rejected claims) is shown in the approval.

## Alternatives considered
| Option | Verdict |
|---|---|
| Mapper with fill tools (the plan's sketch) | wrong order; a fooled model could type your data anywhere |
| **Reader with read-only tools** (chosen) | the agent names fields; answers and filling stay in code |
| No agent | every unreadable form goes to you |

## Consequences / trade-offs
- Fill and submit still run without the LLM, from keys.
- A fooled model can only produce an odd label or hand the form to you — never type, choose, navigate or submit.
- A wrong-but-valid label is possible; it reaches you as a question and in the approval, with a screenshot.
- Offline testing needs a fake model that reads tool results (`FormReaderModel`), including one that obeys an injection.

## Where in the code
- [[apply-form-agent]] — tools, `FormAgentContext`, `stay_on_site`, `build`, `check_reading`, `read`
- [[apply-nodes]] — `read_form`, `_read_with_agent`
- [[Test fakes and fixtures]] — `FormReaderModel`
- [[Test suite#test_form_agent.py]]

## Concepts
- [[create_agent]] · [[Tools and ToolRuntime]] · [[ToolStrategy]] · [[Agent middleware]]
- [[Prompt injection defence]] · [[Workflow vs agent]] · [[Hand-off]]

## Related ADRs
- [[ADR-002-hybrid-workflow]] · [[ADR-032-portal-forms-read-from-the-page]] · [[ADR-034-handoff-to-you]]

## Related
- [[Decisions MOC]]
- [[Ch14-agents]]
- [[Form agent]]
- [[Safety model]]
