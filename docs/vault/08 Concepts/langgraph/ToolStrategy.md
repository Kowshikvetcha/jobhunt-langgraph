---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/agents]
source: src/jobhunt/apply/form_agent.py
milestone: M6c
aliases: [response_format, structured_response, ProviderStrategy, FormReading]
---
# ToolStrategy

> **In one sentence:** `create_agent(..., response_format=ToolStrategy(Schema))` offers the schema to the model as one more tool; calling it ends the loop and the validated object lands in `out["structured_response"]`.

## Why it matters here
The agent's output is not prose: it is a `FormReading` made of field keys, snippet ids and two flags — **no free text** a page could plant.

## How jobhunt uses it
- `FormReading` ([[apply-form-agent]]): `outcome` (`form` / `needs_human`), `blocker` (`none`, `login_required`, `captcha`, `multi_step`, `no_form`), `labels: list[FieldLabel]`.
- `FieldLabel`: `key` (as `list_fields` returned it), `label_from` (snippet ids, never text), `required`.
- `form_agent.read` reads `out.get("structured_response")`; `None` (a call limit ended the loop) means the form goes to you ([[Hand-off]]).
- `check_reading` then accepts only snippets shown for that very field and never lowers `required`.

## The shape
```python
class FieldLabel(BaseModel):
    key: str
    label_from: list[str]   # snippet ids, never text
    required: bool = False

class FormReading(BaseModel):
    outcome: Literal["form", "needs_human"]
    blocker: Literal["none", "login_required", "captcha", "multi_step", "no_form"] = "none"
    labels: list[FieldLabel] = []
```

## Gotchas
- `ProviderStrategy` would use the provider's native JSON mode; the tool form works with any tool-calling model, including the test fake.
- For a plain (non-agent) node, use [[Structured output]] instead.

## Learn more
[[Ch14-agents]] · [[ADR-033-form-agent-constrained-reader]]

## Related
[[create_agent]] · [[Structured output]] · [[Tools and ToolRuntime]] · [[Prompt injection defence]] · [[Fail closed]]
