---
type: config
tags: [jobhunt/config, jobhunt/tailor]
source: src/jobhunt/tailor/select.py, samples/projects.example.json
milestone: M5
aliases: [projects.json, data/projects.json]
---

# data-projects

> **`data/projects.json` — personal projects the tailor may add to a résumé when a job mentions one of their specific tags.**

Template: `samples/projects.example.json` (fictional). Path `Paths.projects` ([[core-settings]]).

## Schema

| Key | Type | Meaning |
|---|---|---|
| `_comment` | string | ignored |
| `max_projects` | int (default 2) | at most this many projects per résumé |
| `generic_tags` | list of strings | tags that never qualify a project on their own (python, docker, sql, ...); replaces the built-in list |
| `projects[]` | list | each `{title, tags[], desc, url}` |
| `projects[].desc` | string | used **verbatim** (never rewritten by the LLM) |

## How it is used

`load_projects()` in [[tailor-select]] (empty catalogue on any error), then `select_projects(jd, catalogue)`:
score each project by its **specific** tags found in the JD, keep the best `max_projects`, most relevant first;
`project_bullet()` renders them. Called from [[tailor-nodes]]. Project choice is a rule, not an LLM decision
([[Rules-first funnel]]).

## Related

- [[tailor-select]]
- [[tailor-nodes]]
- [[Tailor (subgraph)]]
- [[data-resume-source]]
- [[data-folder]]
- [[samples-folder]]
