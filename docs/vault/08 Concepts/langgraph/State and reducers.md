---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/triage/state.py, src/jobhunt/discover/state.py, src/jobhunt/apply/state.py
milestone: M0
aliases: [reducer, Annotated, operator.add, add_counts, custom reducer, state schema]
---
# State and reducers

> **In one sentence:** the state is a `TypedDict` every node reads and updates with a partial dict, and a per-key **reducer** decides how an update combines with the current value (default: replace).

## Why it matters here
Parallel tasks write the same key in one [[Super-step]]; without a reducer LangGraph cannot know which write wins and raises `InvalidUpdateError`. Reducers are what make fan-outs ([[Send fan-out]]) collect cleanly.

## How jobhunt uses it
- `Annotated[list, operator.add]` concatenates: `results` in [[discover-state]], `jd_fetched` / `assessments` / `judgements` in [[triage-state]], `sorted` in [[tracker-state]], `resolved` in [[answers-state]], `checks` in [[tailor-state]].
- `events: Annotated[list[str], operator.add]` in [[apply-state]] is an audit trail: every application node appends one line.
- A **custom reducer**, `add_counts` in [[triage-state]], sums count dicts per key so `select_jobs`, `apply_rules`, `review` and `finish` each report their own numbers.
- State stays JSON-friendly (`model_dump()`, not pydantic objects) because the [[Checkpointer]] serialises it; big data (postings, mail bodies) stays out of state entirely ([[ADR-011-postings-out-of-state]]).

## The shape
```python
def add_counts(left: dict | None, right: dict | None) -> dict:
    out = dict(left or {})
    for key, value in (right or {}).items():
        out[key] = out.get(key, 0) + value
    return out

class TriageState(TypedDict):
    assessments: Annotated[list[dict[str, Any]], operator.add]
    counts: Annotated[dict[str, int], add_counts]
```

## Gotchas
- Parallel updates arrive in no fixed order: nothing downstream may depend on list order.
- A node never mutates state; it returns only the keys it changes.

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch03-parallelism]] · [[Ch05-llm-nodes]] · [[ADR-011-postings-out-of-state]]

## Related
[[StateGraph]] · [[Send fan-out]] · [[Super-step]] · [[Input and output schemas]] · [[Joins]] · [[lib-langgraph]]
