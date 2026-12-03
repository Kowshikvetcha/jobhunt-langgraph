---
type: operations
tags: [jobhunt/operations, jobhunt/howto]
source: docs/walkthrough.md (section 18)
milestone: M10
aliases: [Change guide, How do I change]
---

# Where to change things

> **"I want to… → edit this → then check with that." Settings overrides go in `data/preferences.toml` (defaults in `config/settings.toml`); model overrides in `data/models.toml`.**

## Sources and triage

| You want to… | Change | Then |
|---|---|---|
| add a job source | a fetcher returning `list[Posting]` + one line in `BOARD_FETCHERS` / `FEED_FETCHERS` ([[discover-sources-boards]], [[discover-sources-feeds]]) | a test like [[Test suite#test_sources.py]] |
| tune a gate | `[triage.gates]` in [[data-preferences]] | nothing: the verdict stamp changes, the next triage re-checks (LLM from cache) |
| change a threshold | `[triage.llm]` (`qualify_at`, `skip_below`) | same |
| swap a model | `data/models.toml` `[roles.<role>] model = "provider:model"` ([[config-models]], [[Model roles]]) | `pytest -m live`, `jobhunt eval` |
| change the triage prompt | `triage/prompts.py`, **bump `PROMPT_VERSION`** ([[Prompt version]]) | `jobhunt eval fit` first |
| search Naukri | `[naukri] enabled`, `keywords`, `cities`; automation Chrome logged in | `jobhunt doctor`, `jobhunt discover --only site:naukri` |

## Answers and résumé

| You want to… | Change | Then |
|---|---|---|
| change an answer or mail prompt | `answers/prompts.py`, `tracker/prompts.py` | `jobhunt eval answers` / `eval mail` |
| change date answers | `[work]` day counts in [[data-facts]]; logic in [[answers-dates]] | [[Test suite#test_answers_dates.py]] |
| change a fact | [[data-facts]] | nothing: facts come before the bank |
| correct a saved answer | `jobhunt answers add "<question>" "<answer>"` (same question = same key) | `jobhunt answers list --search` |
| reuse more/fewer similar answers | `[answers] bank_min_score` | a few searches |
| answer a new kind of question by rule | `resolve()` in [[answers-resolvers]] | a case in [[Test suite#test_answers_resolvers.py]] |
| answer a Naukri question ahead of time | [[data-facts]] or `jobhunt answers add` | next drawer uses it |
| add an evaluation case | a line in `samples/evals/*.jsonl` (fictional) | `jobhunt eval <suite>` |
| change the master résumé | [[data-resume-source]] (shape of the sample) | `jobhunt tailor <job> --no-llm` |
| more/fewer rewrite rounds | `[tailor] max_rounds` | `jobhunt tailor <job>` |
| add a tailor rule | `_content_checks` / `check_draft` in [[tailor-checks]] | [[Test suite#test_tailor_rules.py]] |
| change tailor prompts | `tailor/prompts.py`, bump its `PROMPT_VERSION` | [[Test suite#test_tailor_graph.py]], then a real tailor |

## Forms and submitting

| You want to… | Change | Then |
|---|---|---|
| allow live submits | `[submit] enabled = true` + `[gmail] token_path` | `jobhunt doctor`, [[Runbook - live submit]] |
| answer an unconfirmed submit | `jobhunt sent <#> confirmed\|not_sent` | `jobhunt attempts` |
| watch the browser fill | `[browser] headless = false` | `jobhunt apply <job>` |
| support a new field kind | Greenhouse `_fill_one` + `_read_back` ([[apply-channels-greenhouse]]); others `ENUMERATE_JS`, `write()`, `read()` ([[apply-channels-portal]]) | a field in the matching fixture + a test |
| see a real form as the reader does | `portal.read_form()` on its URL (read-only) | add it to the portal fixture |
| change Naukri drawer reading | `READ_JS`, `wait_next`, `write` in [[apply-channels-naukri]] | [[Test suite#test_naukri_flow.py]] |
| stop using the form agent | `[form_agent] enabled = false` | such forms are handed to you |
| record a job you applied to yourself | `jobhunt done <#> applied` | `jobhunt attempts` |

## Running and mail

| You want to… | Change | Then |
|---|---|---|
| run every morning | `jobhunt schedule`; `[runner]`, `[caps]` | `jobhunt run` first; `state/run_status.json` |
| decide in a browser | `jobhunt console --open`; `[console] port` | [[Runbook - console]] |
| read replies | `[gmail] token_path` | `jobhunt track`, `jobhunt progress` |
| ignore more mail / follow another ATS | `[tracker] ignore_subjects` / `ats_domains` | `jobhunt track --no-llm`, `jobhunt mail list --all` |
| tie a mail to a job | `jobhunt mail link <mail> <job>` | `jobhunt progress` |

## Related

- [[CLI reference]]
- [[config-settings]]
- [[Code walkthrough summary]]
- [[Operations MOC]]
- [[Test suite]]
- [[Runbook - evaluations]]
