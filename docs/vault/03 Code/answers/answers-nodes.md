---
type: module
tags: [jobhunt/module, jobhunt/answers]
source: src/jobhunt/answers/nodes.py
milestone: M4
aliases: [answers/nodes.py, jobhunt.answers.nodes, resolve_question, rules_then_bank, propose_and_check, ask_you]
---

# answers-nodes

> **The four nodes of the answers subgraph, and the per-question funnel: rules over your facts, then your saved answers, then a judged LLM proposal, then you.**

## Purpose

`resolve` tries, in order, for ONE question: (1) rules over your confirmed facts ([[answers-resolvers]]), (2) the bank of your past answers ([[answers-bank]], the Store), (3) an LLM proposal checked by a judge (non-sensitive questions only). It returns an item that is `ok`, `ask` (required, nothing reliable) or `skip` (optional, nothing reliable: left blank). Then `ask_you` pauses once for everything left and `save` stores your answers.

## Where it sits

- Wired by [[answers-graph]]; state in [[answers-state]].
- Calls [[answers-questions]] (`fetch_questions`), [[answers-resolvers]], [[answers-bank]], [[answers-prompts]], [[answers-facts]], [[answers-dates]]; [[triage-profile]] (`load_fit_profile`, the masked profile) and [[triage-rules]] (`GateConfig`); [[core-context]] (`get_services`, `get_http`), [[core-budget]], [[core-models]].
- `rules_then_bank` and `_profile_text` are reused by the Naukri drawer answerer in [[apply-submit]]; `propose_and_check` is the target of `jobhunt eval answers` ([[evals-suites]]).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `LLM_KINDS` | const | kinds an LLM may propose for: text, textarea, select, multiselect |
| `_facts`, `facts_for(settings)` | function | `data/facts.toml` loaded and cached by path + modification time (`lru_cache`) |
| `bank_namespace(services)` | function | `("answers", <embedding model>)` |
| `collect_questions` | node (async) | hand-off → none; Naukri reading → questions met after Apply; a `read` reading → its questions (`from_page`); else `fetch_questions` |
| `route_questions` | router | one `Send("resolve", ResolveTask)` per question, or `"ask_you"` |
| `_item`, `_not_answered` | helper | build an `AnswerItem`; not answered → `ask` if required, `skip` if optional (a judge-rejected proposal is shown as a suggestion) |
| `_plain_fact(source)` | helper | facts that may fall back to the form's "Other" option (never salary, work authorization, EEO) |
| `_finalize(q, order, answer, source)` | helper | fits an answer to the question: date check, `RESUME`/`CONSENT` handling, `match_option`, `other_option` for plain facts, else asked |
| `_profile_text` | async | the masked fit profile text ("" when missing) |
| `rules_then_bank` | async | steps 1-2 for one question; returns an `ok` item or None, plus the rules' outcome |
| `resolve_question` | node (async) | the per-question funnel (one `Send` task) |
| `propose_and_check` | async | role `fast` proposes (`Proposal`), role `judge` checks (`AnswerCheck`); raises `BudgetExceeded` |
| `_validate(asks, given)` | helper | every required answer present, dates parse, choices match an option |
| `ask_you` | node, **interrupt** | payload `kind: "questions"` (id, label, kind, options, why, suggestion); loops with `errors` until valid; `abandon` ends it |
| `save` | node (async) | your answers become `ok` / source `you` and are saved to the bank; returns `{answers: {status, source, from_page, counts, items}}` |

## How `resolve_question` decides

```mermaid
flowchart TD
    Q[question] --> R{rules over facts}
    R -- Resolved and fits --> OK([ok])
    R -- Ask, sensitive --> BX{bank: exact key only}
    R -- None / non-sensitive Ask --> B{bank: exact or similar + compatible}
    BX -- hit fits --> OK
    B -- hit fits --> OK
    BX -- miss --> ASK([ask / skip])
    B -- miss, rule had answered --> F([finalize: ask])
    B -- miss, Ask --> ASK
    B -- miss, None --> L{LLM on, profile, kind ok?}
    L -- fast proposes, judge confirms --> OK
    L -- low confidence / judge says no / budget --> ASK
    L -- no --> ASK
```

## Design decisions

[[ADR-022-facts-and-sensitive-answers]] · [[ADR-021-answer-bank-store]] · [[ADR-023-answers-subgraph]] · [[ADR-016-profile-minimisation]] · [[ADR-036-naukri-apply-after-approval]] · [[ADR-008-llm-budget]]

## Concepts used

[[Rules-first funnel]] · [[Send fan-out]] · [[Batched interrupt]] · [[Interrupts]] · [[Store]] · [[Answer bank]] · [[Facts file]] · [[LLM-as-judge]] · [[Structured output]] · [[Model roles]] · [[LLM budget]] · [[Profile minimisation]] · [[Fail closed]]

## Libraries

[[lib-langgraph]] · [[lib-langchain]] · [[lib-pydantic]]

## Config and data

[[config-settings]] (`[answers] bank_min_score`, `llm`) · [[data-facts]] · [[data-profile]] · [[Store database]]

## Tests

[[Test suite#test_answers_flow.py]] · [[Test suite#test_answers_resolvers.py]] · [[Test suite#test_answers_dates.py]] · [[Test suite#test_evals.py]]

## Gotchas

- `# LEARN:` the pause is NOT inside `resolve`: parallel interrupts would pause separately.
- `# LEARN:` writing to the bank is a side effect after the pause, in its own node, and safe to repeat (the key is the question's hash).
- `BudgetExceeded` in one `resolve` task turns that question into an `ask`, not a failed run.
- The bank is searched with `exact_only=True` for sensitive questions (legal, salary, EEO, unlisted skill years).
- Code before `interrupt()` in `ask_you` re-runs on every resume, so it only builds the payload.

## Related

[[pkg-answers]] · [[answers-graph]] · [[answers-resolvers]] · [[answers-bank]] · [[answers-prompts]] · [[apply-submit]] · [[Answers (subgraph)]] · [[Ch10-subgraphs]]
