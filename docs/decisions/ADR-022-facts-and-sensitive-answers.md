# ADR-022: Answers come from a facts file first; legal, salary and self-identification are never answered by an LLM

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M4

## Context
Most form questions have one true answer about you: name, email, years of
experience, notice period, work authorization, expected salary. Some carry
legal weight (authorization, sponsorship), some are private (salary), some are
protected (gender, race, disability). An LLM can phrase well but can also
invent, and a wrong legal or salary answer in a submitted form is costly. The
old pipeline's rule was "never guess".

## Options considered
1. **Let the LLM answer everything from the profile**, with a judge. Fast to build; the judge cannot know a fact the profile does not state, and the profile is masked before LLM calls anyway.
2. **Rules over a typed facts file**, then the bank, then an LLM for the rest, with categories the LLM may never answer.
3. **Ask you for everything not in the bank.** Safe but tiresome: a typical form has 20–30 questions.

## Decision
Option 2.
- `data/facts.toml` (gitignored; template `samples/facts.example.toml`) holds confirmed facts, validated by the `Facts` pydantic model: identity, work, authorization (home / foreign), salary, self-identification mode, per-skill years.
- `resolvers.resolve()` answers from facts by ported, tested rules. Legal answers depend on the job's country (home vs foreign). Salary must match exactly one fact and its currency. Self-identification is answered from facts or declined.
- Order per question: rules → bank (exact only for sensitive questions) → `fast` proposes from the masked profile, `judge` must confirm (non-sensitive only) → ask you (required) or leave blank (optional).
- Facts never go to the LLM; the LLM sees only the masked profile (ADR-016).
- An answer is fitted to the form's options strictly (`match_option`: exact, whole-word prefix, alias, number in a range; never a substring). A number on a shared range boundary takes the range that starts there for years and the one that ends there for days; any other ambiguity is asked.

## Consequences
- On a real 26-question form: 19 answered from facts and rules, 7 asked, 0 guessed.
- Facts change in one place (`facts.toml`) and every later form follows; the bank never overrides a fact.
- Skill years default to total experience when the skill is on your profile, unless `[skills.years]` says otherwise: keep that table current.
- More questions are asked than an LLM-first design would ask; your answers go to the bank, so each is asked once.

## Links
- `src/jobhunt/answers/facts.py`, `src/jobhunt/answers/resolvers.py`, `src/jobhunt/answers/prompts.py`
- `tests/test_answers_resolvers.py`
- ADR-014 (rules first, LLM extracts facts), ADR-016 (masked profile)
