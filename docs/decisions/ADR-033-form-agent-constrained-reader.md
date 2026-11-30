# ADR-033: The form agent reads forms; it never fills them

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M6c

## Context
Some forms cannot be read by code (ADR-032): the question is a `<div>` beside
its input with every question and input as siblings, or the form sits behind
one of several "Apply" buttons. The plan (and ADR-002) reserved the project's
one agent for this. The plan sketched it as a **mapper**: tools to fill,
select, upload and read back, mapping fields onto approved answer keys, its
fill plan replayed at submit without the LLM.

Two problems with the mapper surfaced while designing M6c:
- Order. Answers come from the answers subgraph, which needs the questions
  first; a mapper after answering can only reuse answers that already exist,
  so a new question on an unreadable form could never be asked.
- Risk. Fill tools let a model that believes the page put your data into a
  field of the page's choosing.

## Options considered
1. **Mapper with fill tools** (the plan's sketch).
2. **Reader with read-only tools**: the agent only names the fields; the answers subgraph answers them; code fills them by key.
3. **No agent**: every form code cannot read goes to you.

## Decision
Option 2, in `apply/form_agent.py`, run by `read_form` only when code's reading
is incomplete (no fields, or a required field without a name).
- `create_agent` with tools `list_fields`, `field_text(key)`, `reveal_form(button_id)`; the live page in the run's context (`ToolRuntime`), never an argument.
- `response_format=ToolStrategy(FormReading)`: field keys, **snippet ids** for labels, a `required` flag, or `needs_human` with a fixed blocker. No free text anywhere.
- `check_reading` accepts a label only from snippets a tool showed for that very field; unknown keys are rejected; `required` can only be raised.
- Middleware: `ModelCallLimitMiddleware` (end), `ToolCallLimitMiddleware` (continue), `stay_on_site` (`wrap_tool_call`: every call recorded, all refused off the posting's site).
- `checkpointer=False` and `durability="exit"` (nothing of the agent is saved in the thread); budget tracked under `[form_agent] role` (default `fast`); `BudgetExceeded`, a call limit, an off-site page or a required field left unnamed hand the form to you (ADR-034).
- The answer is part of the thread's `reading` (source "form agent", tool calls, rejected claims) and shown in the approval ("questions read from the form agent").

## Consequences
- What the plan wanted is kept: the fill and the submit run without the LLM, from keys.
- A model fooled by the page can only produce an odd label (page text) or hand the form to you; it cannot type, choose, navigate or submit.
- A wrong but valid label is possible; it reaches you as a question and in the approval, with a screenshot.
- Testing an agent offline needs a fake model that reads tool results (`tests/fakes.py: FormReaderModel`), including behaviours that obey an injection.

## Links
- https://docs.langchain.com/oss/python/langchain/agents
- https://docs.langchain.com/oss/python/langchain/middleware
- `src/jobhunt/apply/form_agent.py`, `tests/test_form_agent.py`, `docs/learn/14-agents.md`
- ADR-002 (hybrid workflow), ADR-032, ADR-034
