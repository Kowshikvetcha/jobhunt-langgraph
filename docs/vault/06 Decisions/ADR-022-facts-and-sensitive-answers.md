---
type: adr
tags: [jobhunt/adr, jobhunt/answers, jobhunt/safety]
source: docs/decisions/ADR-022-facts-and-sensitive-answers.md
milestone: M4
aliases: [ADR-022, "ADR 022", Facts and sensitive answers]
---

# ADR-022: Answers come from a facts file first; legal, salary and self-identification are never answered by an LLM

> **Per question: rules over `data/facts.toml` → the bank (exact only for sensitive) → `fast` proposes from the masked profile and `judge` must confirm (non-sensitive only) → ask you or leave blank. Options are fitted strictly.**

## Status
Accepted · **M4** · 2026-11-29

## Context
- Most form questions have one true answer about you; some carry legal weight (authorisation, sponsorship), some are private (salary), some protected (gender, race, disability).
- An LLM phrases well but can invent; a wrong legal or salary answer in a submitted form is costly. The old rule was "never guess".

## Decision
- **Option 2.** `data/facts.toml` (gitignored; template `samples/facts.example.toml`), validated by the `Facts` pydantic model: identity, work, authorisation (home / foreign), salary, self-identification mode, per-skill years.
- `resolvers.resolve()` answers from facts by ported, tested rules: legal answers depend on the job's country (home vs foreign); salary must match exactly one fact and its currency; self-identification answered from facts or declined.
- Facts **never** go to the LLM; it sees only the masked profile.
- **Strict option fitting** (`match_option`): exact, whole-word prefix, alias, number in a range — never a substring. A number on a shared range boundary takes the range that *starts* there for years and the one that *ends* there for days; any other ambiguity is asked.

## Alternatives considered
| Option | Verdict |
|---|---|
| LLM answers everything from the profile, with a judge | the judge can't know a fact the profile doesn't state; profile is masked anyway |
| **Rules over a typed facts file → bank → checked LLM → you** (chosen) | facts are authoritative; LLM barred from sensitive categories |
| Ask you everything not in the bank | safe but 20–30 questions a form |

## Consequences / trade-offs
- On a real 26-question form: 19 answered from facts and rules, 7 asked, 0 guessed.
- Facts change in one place and every later form follows; the bank never overrides a fact.
- Skill years default to total experience when the skill is on your profile, unless `[skills.years]` says otherwise — keep it current.
- More questions are asked than an LLM-first design would; your answers go to the bank, so each is asked once.

## Where in the code
- [[answers-facts]] — the `Facts` model
- [[answers-resolvers]] — `resolve`, `match_option`
- [[answers-prompts]] — proposal and judge prompts
- [[answers-nodes]] — `resolve_question`, `propose_and_check`
- [[data-facts]]
- [[Test suite#test_answers_resolvers.py]]

## Concepts
- [[Facts file]] · [[Fail closed]] · [[LLM-as-judge]]
- [[Profile minimisation]] — what the proposer reads
- [[Answer bank]] — the second source

## Related ADRs
- [[ADR-014-rules-first-llm-facts]] — rules first, LLM extracts facts
- [[ADR-016-profile-minimisation]] — masked profile
- [[ADR-021-answer-bank-store]] — the bank
- [[ADR-041-evaluations]] — the answers suite measures false answers

## Related
- [[Decisions MOC]]
- [[Ch09-store-memory]]
- [[Answers (subgraph)]]
- [[Safety model]]
