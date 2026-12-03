---
type: module
tags: [jobhunt/module, jobhunt/tracker, jobhunt/rules]
source: src/jobhunt/tracker/rules.py
milestone: M8
aliases: [tracker/rules.py, jobhunt.tracker.rules, STAGE, screen, match, company_keys]
---
# tracker-rules

> The tracker's rules: which mail is about an application (screen), and which application it is about (match). Plain functions, no LangGraph, no LLM.

## Purpose
The same split as triage ([[Rules-first funnel]]): rules first (free, exact; most mail never reaches a
model), the LLM only for what rules cannot read (rejection or interview?), and code for the decision
that changes data. A model's "company" is a fact to match, never the match itself
([[ADR-037-tracker-rules-batched-llm-code-match]]).

## Where it sits
- `screen` and `match` are called by [[tracker-nodes]]; `STAGE` also by [[cli]] (`progress`) and [[web-app]].
- Uses `normalize_company`, `normalize_title` from [[core-attempts]]; `TrackerSettings` from [[core-settings]].

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `STAGE` | dict | category → stage: confirmation, assessment, interview, offer, rejection (recruiter/other: none) |
| `JOB_WORDS` | regex | application, interview, assessment, offer, position, hiring, shortlist, next steps, ... |
| `FREEMAIL` | set | mailbox domains that say nothing about a company |
| `SENDER_NOISE` | set | words in a sender name that are not the company (talent, team, noreply, ATS names, ...) |
| `GENERIC` | set | company words too common to identify a company alone (data, tech, solutions, ...) |
| `parse_sender(sender)` | function | `(name, address, domain)` |
| `domain_in(domain, domains)` | function | exact or subdomain match |
| `screen(meta, companies, cfg)` | function | `(read further?, why)` |
| `names_company(text, company)` | function | all distinctive words of the company appear as whole words |
| `company_keys(stated, sender, skip_domains)` | function | names this mail could be from, most trusted first |
| `same_company(a, b)` | function | equal after normalising (with ≥ 1 distinctive word), or one's distinctive words inside the other's |
| `title_score(a, b)` | function | Jaccard word overlap of two titles |
| `match(mail, candidates, skip_domains)` | function | `(application, how)` or `(None, why not)` |

## The screen rules (in order, metadata only)
1. subject matches `ignore_subjects` (codes, alerts, newsletters) → ignored
2. sender domain in `ats_domains` → read further
3. sender name, subject or snippet names a company you applied to → read further
4. job words in subject or snippet → read further
5. otherwise → ignored; the body is never downloaded

## The match rules
1. Keys: the company the mail names is the **only** key; else the sender name minus noise words, then the sender's domain (not mailbox or ATS domains). No key → unmatched.
2. Only applications created before the mail arrived; sent ones first, then all.
3. One application at that company → it (`company`). Several → the best title if score ≥ 0.5 and strictly best (`company+title`); else unmatched "link it yourself".

## Design decisions
[[ADR-037-tracker-rules-batched-llm-code-match]] · [[ADR-038-mail-privacy]]

## Concepts used
[[Rules-first funnel]] · [[Job progress stages]] · [[Fail closed]]

## Libraries
[[lib-python-stdlib]] (`re`, `email.utils.parseaddr`).

## Config and data
`[tracker] ats_domains`, `ignore_subjects` ([[config-settings]], [[data-preferences]]); candidates from [[table-applications]] / [[table-attempts]] via [[core-mail-store]].

## Tests
[[Test suite#test_tracker.py]] — `test_screen`, `test_company_keys_and_matching_words`, `test_match_takes_only_what_it_can_be_sure_of`, `test_stages_only_move_forward`.

## Gotchas
- A domain is not a company: an early matcher fell back to the sender's domain and tied a rejection to the wrong company ([[Ch15-classification-streaming]]).
- Legal suffixes hide generic names: two companies equal only in generic words do not match.
- A wrong category is possible; a wrong *match* is designed not to be: ambiguity goes to you ([[CLI reference#jobhunt mail link]]).

## Related
[[tracker-nodes]] · [[tracker-prompts]] · [[core-mail-store]] · [[pkg-tracker]] · [[ADR-037-tracker-rules-batched-llm-code-match]] · [[Ch15-classification-streaming]]
