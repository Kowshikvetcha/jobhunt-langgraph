---
type: chapter
tags: [jobhunt/chapter, jobhunt/learn, jobhunt/agent]
source: docs/learn/14-agents.md
milestone: M6c
aliases: ["Chapter 14", "14 — Agents"]
---

# Ch14 — Agents: a form reader that cannot do harm

> **Most non-Greenhouse forms are read by code; an agent with read-only tools names fields only when code can't; forms nobody should automate are handed to you. The agent's design starts from "what can it do if it believes the page?"**

## The problem
Lever, Ashby, Workable, SmartRecruiters, Recruitee and Breezy publish no question list. Three cases: **code can read it** (labels in markup); **code can't** (questions in sibling `<div>`s, forms behind one of several Apply buttons) → an agent; **nobody should** (account, captcha) → you.

```mermaid
flowchart LR
    load_job --> read_form & tailor
    read_form -- "every required field named" --> answers
    read_form -. "no fields / unnamed required" .-> agent[["form agent: read-only tools"]]
    agent -- "checked reading" --> answers
    read_form -. "account / captcha / off-site" .-> handoff{{"handoff: you apply"}}
    answers --> fill_form --> prepare --> approve{{approve}}
```

## Concepts taught
- [[Workflow vs agent]] — the one agent runs only when code gives up; its result returns as data.
- [[create_agent]] — builds a small graph (model ↔ tools); ordinary compiled graph inside the `read_form` node.
- [[Tools and ToolRuntime]] — `list_fields`, `field_text(key)`, `reveal_form(button_id)`; the page comes through context, and the context keeps a registry of every snippet shown. No tool can type, pick, upload, navigate or submit.
- [[ToolStrategy]] — `FormReading` as the last tool call: keys, **snippet ids** (no free text), `required`, or `needs_human` with a fixed blocker.
- [[Agent middleware]] — model-call limit (end), tool-call limit (continue), `stay_on_site` via `wrap_tool_call` (also records calls to tools that don't exist).
- [[Prompt injection defence]] — layered: capability, no free text, every claim checked (`check_reading`), same site only, you approve, and (weakest) the prompt. A fake model that *obeys* an injected note only produces an odd question.
- An agent inside a node — `checkpointer=False`, `durability="exit"`.
- The code reader — [[Field key]], [[Accessible name]] order, field's own block, kinds incl. read-only comboboxes; questions are the fields.
- [[Hand-off]] — `jobhunt done <#> applied|skipped`; "applied" becomes a confirmed attempt.

## What live reads taught
Lever's unlabelled custom questions (→ field's own block), labels containing their upload button, placeholders tried too early, Workable's hidden icon text and read-only comboboxes, SmartRecruiters' bot check (→ handed to you). Each is now in the local fixture.

## In this repo
- [[apply-channels-portal]] — `ENUMERATE_JS`, `find_form_target`, `open_form`, `read_form`, `questions_from`, `write`, `read`, `fill_form`, `submit_button`, `wait_outcome`
- [[apply-form-agent]] — tools, `FormAgentContext`, `stay_on_site`, `build`, `check_reading`, `read`
- [[pkg-apply-channels]] — `target()`
- [[apply-nodes]] — `read_form`, `_read_with_agent`, `handoff`, `_record_handoff`
- [[answers-nodes]] — `collect_questions` · [[answers-dates]] — relative dates
- [[core-attempts]] — `record_manual`
- [[Test suite#test_portal_form.py]] · [[Test suite#test_form_agent.py]] · [[Test suite#test_portal_flow.py]] · graph: [[Form agent]]

## Gotchas we hit
- **A field key that changed between loads** (random id tails) → fall back to the label key.
- **A masked date box drops a pasted value** → dates are their own kind, typed on the day.
- **A cookie dialog blocks clicks** → keys and `fill()`; jobhunt never answers consent dialogs.
- **Agent in a `durability="sync"` run crashed** (`_put_checkpoint_fut`) → invoke with `durability="exit"`.
- **The limit middleware's message counted as a model call** → count messages with response metadata.
- **15 s waits for fields that never come** → stop early on an Apply button with no field.
- **The agent test page stopped needing the agent** once the reader improved → rebuilt.
- Tests that assumed "no ATS means approve" now hit the hand-off.

## Try it
- [[CLI reference#jobhunt doctor]] ("form agent" row) · [[CLI reference#jobhunt apply]] (`lever:<board>:<id>`) · [[CLI reference#jobhunt review]] · [[CLI reference#jobhunt done]]
- Experiments: a made-up snippet id; remove `stay_on_site`; disable the agent; `ToolCallLimitMiddleware` with `exit_behavior="end"`.

## ADRs
- [[ADR-032-portal-forms-read-from-the-page]] · [[ADR-033-form-agent-constrained-reader]] · [[ADR-034-handoff-to-you]] · [[ADR-002-hybrid-workflow]]

## Next chapter
→ [[Ch15-classification-streaming]]

## Related
- [[Learn MOC]]
- [[Form agent]]
- [[lib-langchain]]
- [[Safety model]]
