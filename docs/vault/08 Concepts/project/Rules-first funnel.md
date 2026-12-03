---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/llm]
source: src/jobhunt/triage/nodes.py, src/jobhunt/triage/rules.py, src/jobhunt/tracker/rules.py, src/jobhunt/tailor/checks.py
milestone: M2
aliases: [funnel, rules first, cheapest filter first]
---
# Rules-first funnel

> **In one sentence:** run the cheapest, exact filters first and give the LLM (and then the judge) only what survives, each stage seeing only what the previous one passed.

## Why it matters here
Rules are free and auditable but blind to meaning; an LLM on everything is costly and unverifiable. Combined, a full triage run over ~19,400 jobs cost about $0.25 ([[ADR-014-rules-first-llm-facts]]).

## How jobhunt uses it
- **Triage** ([[triage-nodes]], [[triage-rules]]): `select_jobs` title gate (regex) → `apply_rules` (work mode, years, keyword score, location, sponsorship, [[Home-country gates]]) → `assess_fit` (`fast`) → `judge` only for borderline scores (45–69).
- **Tracker** ([[tracker-rules]]): `screen` decides from sender, subject and snippet; ignored mail is never downloaded or sent to a model.
- **Tailor** ([[tailor-checks]]): code rules in `check_draft` first; the judge sees only drafts that pass them.
- **Answers** ([[answers-nodes]]): rules over the [[Facts file]] → [[Answer bank]] → LLM proposal checked by the judge → you.

## The shape
```text
19,383 jobs → title gate 1,455 → other rules 36 → LLM fit 36 → judge 22 → 22 qualified
   free          free              free           ~$0.03       ~$0.22
```

## Gotchas
- Porting found bugs in the old rules ("not a remote role" read as remote).
- Prompt or profile changes must re-triage: the verdict stamp is settings + [[Prompt version]] + profile hash.
- The judge was ~90 % of triage cost: narrow the borderline band or point `judge` at a cheaper model.

## Learn more
[[Ch05-llm-nodes]] · [[Ch06-models-judges-cost]] · [[Ch15-classification-streaming]]

## Related
[[LLM-as-judge]] · [[Structured output]] · [[Triage (graph)]] · [[Tracker (graph)]] · [[Batched classification]]
