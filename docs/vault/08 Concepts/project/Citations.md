---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/llm]
source: src/jobhunt/tailor/prompts.py, src/jobhunt/tailor/checks.py
milestone: M5
aliases: [sources, DraftBullet, r1.b2, cited bullets]
---
# Citations

> **In one sentence:** every bullet the tailor's writer returns carries the ids of the master-résumé bullets it states (`sources: ["r1.b2"]`), so code and the judge check each claim against one or two lines instead of the whole résumé.

## Why it matters here
Checking "is this true?" against a whole résumé is vague; against the cited lines it is concrete and mostly mechanical.

## How jobhunt uses it
- `DraftBullet.sources` in [[tailor-prompts]]; master bullets get ids like `r1.b2` when [[tailor-resume]] parses `data/resume_source.md` ([[data-resume-source]]).
- [[tailor-checks]] `check_draft` / `_content_checks`: citations must exist and belong to the **same role**; no number, tech term or private placeholder the cited bullets lack; no job keyword your résumé never uses.
- The judge (`FactCheck`) gets each item with its cited source texts ([[LLM-as-judge]]).
- A failing item reverts to the bullets it cited (`repair`).

## The shape
```python
class DraftBullet(BaseModel):
    text: str = Field(description="The bullet: one sentence, or two short ones")
    sources: list[str] = Field(description="Ids of the master bullets it states, e.g. ['r1.b2']")
```

## Gotchas
- A skill listed under "Skills" is **not** evidence for a role's bullet; only the summary may draw on the whole résumé.
- Whole-word matching: "Spark" is not "PySpark" — deliberately flagged; the writer is told to use your wording.

## Learn more
[[Ch11-workflow-patterns]] · [[ADR-024-tailor-evaluator-optimizer]] · [[Test suite#test_tailor_rules.py]]

## Related
[[Evaluator-optimizer]] · [[Fail closed]] · [[Structured output]] · [[Reversible masking]] · [[Tailor (subgraph)]]
