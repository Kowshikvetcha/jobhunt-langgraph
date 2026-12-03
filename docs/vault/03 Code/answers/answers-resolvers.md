---
type: module
tags: [jobhunt/module, jobhunt/answers, jobhunt/rules]
source: src/jobhunt/answers/resolvers.py
milestone: M4
aliases: [answers/resolvers.py, jobhunt.answers.resolvers, resolve, match_option, norm_label, other_option]
---

# answers-resolvers

> **Deterministic answers from your confirmed facts, and strict fitting of an answer to a form's options. Never guesses.**

## Purpose

Ported from the old pipeline's label resolver and skills matcher. `resolve()` returns one of:
- `Resolved(answer, source, detail)` — a rule answered from `data/facts.toml` or the job;
- `Ask(why, sensitive, category)` — a question whose fact is missing or does not fit; sensitive ones (legal, salary, EEO, unlisted skill) may then only be answered by an exact bank match, never by an LLM;
- `None` — no rule applies: try the bank, then the LLM.

An empty fact, an unknown jurisdiction, an unknown currency or an answer fitting no option is `Ask`. One exception, for plain facts only: a value no option names may take the form's own "Other" option.

## Where it sits

Called by `rules_then_bank` / `_finalize` / `_validate` in [[answers-nodes]]. `match_option` and `norm_label` are reused by [[apply-channels-greenhouse]], [[apply-channels-portal]], [[apply-submit]], [[answers-bank]] and [[evals-suites]]; `RESUME` by [[apply-form]]; `EEO_RE` by the portal reader. Depends on [[answers-facts]], [[answers-dates]], [[answers-questions]], [[triage-rules]] (`GateConfig` home/foreign country tests) and `TECH_TERMS` from [[tailor-select]].

## Sentinels and types

| Name | Meaning |
|---|---|
| `RESUME` | "upload the tailored résumé here" |
| `CONSENT` | an acknowledgement / privacy consent → "Yes" or the agreeing option |
| `DECLINE` | decline self-identification → the option that declines |
| `Resolved`, `Ask`, `Outcome` | dataclasses / union above |
| `norm_label(s)` | lowercase, `*` removed, non-alphanumerics → single spaces |

## The rules, in `resolve()` order

| # | Rule | Questions it answers | Logic (no real values) |
|---|---|---|---|
| 1 | Files | file fields | résumé / CV / curriculum vitae label or `resume*` id, not a cover letter, not an autofill box → `RESUME`; other files → None |
| 2 | Consent (`CONSENT_RE`) | privacy policy, terms and conditions, acknowledgements, consent about data | → `CONSENT` |
| 3 | EEO (`EEO_RE` or section `eeo`) | gender, race/ethnicity, veteran, disability, Hispanic/Latino | facts mode "answer" with a value → that fact; else the question's decline option or `DECLINE`; no options → `Ask` |
| 4 | Legal (`LEGAL_RE`) via `_legal` | authorization, sponsorship, visa, work permit, right to work (clearance, criminal, non-compete → Ask) | sponsorship vs authorized; jurisdiction home/foreign from the question's country, else the job's location; both or neither → `Ask`; empty fact → `Ask` |
| 5 | Pay (`PAY_RE`) via `_pay` | salary, CTC, compensation, LPA | must tell current from expected (else Ask); one currency at most; current → current-salary fact (currency must agree); expected → by asked currency or jurisdiction → home or foreign expected fact; never converts |
| 6 | Referral (`REFERRAL_RE`) | "how did you hear about us" | from `SOURCE_REFERRAL` by the job's source/ATS (e.g. company website, the job board's name) |
| 7 | Identity (`IDENTITY_RULES`) | preferred/first/last/full name, email, phone, LinkedIn, GitHub, website, current location/city, country, state | the identity fact; preferred name falls back to first name, full name to first + last, location to city; missing → non-sensitive `Ask` |
| 8 | Last working day | "LWD", "last working day" | with `last_working_days` set: a date field keeps "in N days, a weekday"; a text field gets today's computed date |
| 9 | Current job | currently working, current company/employer, current title/designation, working US hours | the work fact, else None |
| 10 | Naukri screeners (`_screeners`) | "ex-X employee? (else NA)", "X certification? (else NA)", "willing to relocate to P?" (or "if not in P, …relocate?") | X not among your employers → "NA"/"No", one of them → Ask; no certification of yours mentions X → "NA", else Ask; P in relocate-yes / relocate-no lists → Yes / No, else Ask |
| 11 | Years (`_years`) | "years of experience", "do you have N+ years in X?" | yes/no threshold questions compare your years (per-skill, else total when the skill is on your profile, else `unlisted_years`) with N → Yes/No; overall-years wording → total; "years … in X" → `years_for(X)` |
| 12 | Total experience | "Total IT experience" (no "years") | total, or one skill's years |
| 13 | "Do you have experience with X?" | skill experience yes/no | "Yes" only when `skill_known(X)` on your profile; else None |
| 14 | Availability date (date fields) | start / joining / notice / "when can you" → `notice_days`; availability / interview / earliest → `available_days` if set | kept relative: "today" or "in N days"; birth dates etc. → None |
| 15 | Notice (`_notice`) | notice period, start date, how soon, "join within N days" | "within N days?" → Yes/No against `notice_days`; notice → "Immediately" or "N days"; else "Within N days" |

Skill helpers: `_skill_words` (drops qualifier words), `skill_known` (every fact-bearing word on the profile, tolerating a form's typo), `typo_of` (narrow optimal-string-alignment match: 6+ letters, 1 edit, 2 from 9 letters, unique nearest, never a real tech term), `years_for`.

## Fitting to options: `match_option(options, want)`

In order: `DECLINE` → the single declining option; `CONSENT` → the single agreeing option (never "disagree/not/decline"); exact normalised match (city aliases unified, e.g. old and new city names); whole-word **prefix** on either side, unique only, never for a bare number; a declared alias (country codes/names); "N days" against an option naming N; "immediately"; finally `_range_option`: a number picks the option whose range holds it ("4-6 Years", "13yrs+", "less than 3"); salary options in LPA convert rupees to lakhs (`_lakhs`, other currencies refused); several open bounds → the tightest; a shared boundary → years take the range that starts there, days the one that ends there; anything else → None (asked). **Never a substring**: "No" must not match "Yes - I will need sponsorship".

`other_option(options, want)`: the single "Other" option for a definite text value whose first word no option shares; never numbers, yes/no or sentinels.

## Design decisions

[[ADR-022-facts-and-sensitive-answers]] · [[ADR-014-rules-first-llm-facts]] · [[ADR-017-home-country-gates]] · [[ADR-036-naukri-apply-after-approval]]

## Concepts used

[[Rules-first funnel]] · [[Facts file]] · [[Fail closed]] · [[Home-country gates]] · [[Answer bank]]

## Libraries

[[lib-python-stdlib]]

## Config and data

[[data-facts]] · [[data-profile]] (via the profile text) · [[config-settings]] (`[triage.gates]` home names)

## Tests

[[Test suite#test_answers_resolvers.py]] · [[Test suite#test_form_rules.py]] · [[Test suite#test_answers_dates.py]]

## Gotchas

- `# LEARN:` a lakh is 100,000 rupees and LPA is lakhs per annum: a figure of a lakh or more is rupees, below 1,000 is already lakhs, in between is neither and is asked.
- Fixed in the port: the prefix rule let "5" pick "5-10 years" when "0-5 years" also holds 5; numbers go through the range logic only.
- A real form offered ranges with units glued to numbers ("0-3yrs", "15 Days - 30 days"); the patterns accept them.
- Typo tolerance is deliberately narrow: a wrong match would put your years against a skill you may not have.

## Related

[[pkg-answers]] · [[answers-nodes]] · [[answers-facts]] · [[answers-dates]] · [[answers-bank]] · [[triage-rules]] · [[Ch09-store-memory]]
