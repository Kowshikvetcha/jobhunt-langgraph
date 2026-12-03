---
type: moc
tags: [jobhunt/moc, jobhunt/learn]
source: docs/learn/
aliases: [Learning path, Chapters, docs/learn]
---

# Learn MOC

> **The 18 learning chapters (`docs/learn/00–17`), one per milestone step, that teach LangGraph through this project. Read them in order; each ends with commands to run.**

## Suggested reading order
1. [[Ch00-roadmap]] — what you build and why it's mostly workflow.
2. **Foundations (M0):** [[Ch01-langgraph-mental-model]] → [[Ch02-tooling]].
3. **Parallel and reliable (M1):** [[Ch03-parallelism]] → [[Ch04-reliability]].
4. **LLMs as nodes (M2):** [[Ch05-llm-nodes]] → [[Ch06-models-judges-cost]].
5. **Pause and resume (M3):** [[Ch07-checkpoints-threads]] → [[Ch08-interrupts]].
6. **Memory and composition (M4–M5):** [[Ch09-store-memory]] → [[Ch10-subgraphs]] → [[Ch11-workflow-patterns]].
7. **Acting on the world (M6):** [[Ch12-browser-nodes]] → [[Ch13-side-effects]] → [[Ch14-agents]].
8. **Classifying and serving (M8–M9):** [[Ch15-classification-streaming]] → [[Ch16-serving-graphs]].
9. **Measuring (M10):** [[Ch17-evaluating-llm-systems]].

M7 (Naukri) has no chapter of its own: it adds sections to Ch04 §7 (idle timeout), Ch08 §8 (a question after approval), Ch12 §7 (attach mode) and Ch13 §10 (a click that may be the side effect).

Keep the [[Glossary]] open alongside; concept notes in [[Concepts MOC]] go deeper on each idea.

## Milestone → what was built → chapter
| Milestone | What was built | Chapter(s) |
|---|---|---|
| M0 | Setup, model roles, budget, privacy guards, JD-summary graph with a judge loop | [[Ch01-langgraph-mental-model]], [[Ch02-tooling]] |
| M1 | Discover graph: every board and feed in parallel, source health, new-board discovery | [[Ch03-parallelism]], [[Ch04-reliability]] |
| M2 | Triage graph: rules first, LLM facts → code verdict, judge on borderline | [[Ch05-llm-nodes]], [[Ch06-models-judges-cost]] |
| M3 | Application thread per attempt, review and approval pauses, cross-process resume | [[Ch07-checkpoints-threads]], [[Ch08-interrupts]] |
| M4 | Answer bank in the Store; answers subgraph with one batched pause | [[Ch09-store-memory]], [[Ch10-subgraphs]] |
| M5 | Tailor subgraph: evaluator-optimizer, reversible masking, PDF | [[Ch11-workflow-patterns]] |
| M6a | Greenhouse dry-run fill with read-back | [[Ch12-browser-nodes]] |
| M6b | Live submit at most once, emailed security codes | [[Ch13-side-effects]] |
| M6c | Other ATS forms read from the page, the form agent, hand-off | [[Ch14-agents]] |
| M7 | Naukri: browser scan in discover, apply after approval | Ch04, Ch08, Ch12, Ch13 (sections) |
| M8 | Tracker over Gmail: rules, checked batches, code match, streaming | [[Ch15-classification-streaming]] |
| M9 | Daily runner + local web console | [[Ch16-serving-graphs]] |
| M10 | Evaluation suites through LangSmith's evaluator API | [[Ch17-evaluating-llm-systems]] |

## How each chapter is shaped
Every chapter in the repo follows the same five parts, and every vault chapter note mirrors them:
1. **The problem** — what the pipeline needs at this point.
2. **The concept** — the LangGraph idea that solves it, linked to official docs (vault: *Concepts taught*, linking concept notes).
3. **In this repo** — exact files and functions (vault: links to module and graph notes).
4. **Gotchas we hit** — what went wrong or surprised us while building it.
5. **Try it** — commands and small experiments (vault: links into [[CLI reference]]).

Vault notes add two sections: **ADRs** (the decisions behind the chapter) and **Next chapter**.

## Related
- [[Home]]
- [[Decisions MOC]]
- [[Concepts MOC]]
- [[Graphs MOC]]
- [[Milestones and timeline]]
- [[Glossary]]
