---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/privacy]
source: src/jobhunt/answers/facts.py, src/jobhunt/answers/resolvers.py, samples/facts.example.toml
milestone: M4
aliases: [facts.toml, Facts, load_facts, confirmed facts]
---
# Facts file

> **In one sentence:** `data/facts.toml` holds confirmed answers about you that rules answer form questions from — and that are never sent to an LLM.

## Why it matters here
Identity, work authorisation, salary and self-identification are the questions a guess must never answer. Rules over confirmed facts answer them exactly; anything missing goes to you ([[ADR-022-facts-and-sensitive-answers]]).

## How jobhunt uses it
- `Facts` in [[answers-facts]]: sections `identity`, `work`, `work_authorization`, `salary`, `eeo`, `skills` (skill years); `load_facts(path)` returns an empty `Facts()` when the file is missing.
- [[answers-resolvers]] `resolve(question, facts, job, cfg, profile)` answers from facts only (legal, pay, notice period, years per skill, screeners); sensitive questions that facts cannot settle become `Ask`.
- `facts_for(settings)` in [[answers-nodes]] caches by file mtime. Also read by `render` (file name) and by `form.calling_code`.
- Template: `samples/facts.example.toml` ([[samples-folder]]); purpose and schema in [[data-facts]].

## The shape
```python
class Facts(BaseModel):
    identity: Identity = Identity()
    work: Work = Work()
    work_authorization: WorkAuthorization = WorkAuthorization()
    salary: Salary = Salary()
    eeo: EEO = EEO()
    skills: Skills = Skills()
```

## Gotchas
- Facts come **before** the [[Answer bank]]: change one line and every future form follows.
- The file is gitignored; its values belong in [[data-private-values]] too so traces mask them.

## Learn more
[[Ch09-store-memory]] · [[ADR-022-facts-and-sensitive-answers]] · [[Test suite#test_answers_resolvers.py]]

## Related
[[Answer bank]] · [[Profile minimisation]] · [[Privacy model]] · [[data-facts]] · [[Answers (subgraph)]]
