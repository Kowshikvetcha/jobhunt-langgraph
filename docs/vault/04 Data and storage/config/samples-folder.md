---
type: config
tags: [jobhunt/config, jobhunt/evals]
source: samples/
milestone: M0
aliases: [samples/, samples folder]
---

# samples-folder

> **`samples/` — tracked, fictional files: templates for `data/` and the evaluation sets. Safe to read and share.**

## Templates (copied to `data/` by `jobhunt init`, [[core-setup]])

| File | Becomes | Note |
|---|---|---|
| `boards.example.json` | `data/boards.json` | [[data-boards]] |
| `facts.example.toml` | `data/facts.toml` | [[data-facts]] |
| `profile.example.md` | `data/profile.md` | [[data-profile]] |
| `resume.example.md` | `data/resume_source.md` | [[data-resume-source]] |
| `projects.example.json` | `data/projects.json` | [[data-projects]] |
| `private_values.example.txt` | `data/private_values.txt` (comments only) | [[data-private-values]] |

All describe the same fictional person (a data engineer with ~4 years' experience), so the eval sets can
judge answers against `profile.example.md`.

## Other samples

| File | Used by |
|---|---|
| `jd_example.txt` | a fictional ML-engineer posting: default input of `jobhunt hello`, which runs the [[JD summary (graph)]] playground |
| `triage_eval.jsonl` (10 cases) | `fit` suite: `{id, label (expected verdict), title, company, location, jd}` |
| `evals/answers.jsonl` (12 cases) | `answers` suite: `{id, label (question), kind, options, expect, why}` |
| `evals/mail.jsonl` (14 cases) | `mail` suite: `{id, sender, subject, body, expect: {category, company, role}}` |

Suites are defined in [[evals-suites]], loaded by `load_cases(paths.samples, suite)` in [[evals-harness]];
results land in the [[Evaluation runs folder]]. `test_live_triage_eval.py` also runs the fit set ([[Live tests]]).

## Why fictional

The repo is public: real data lives only in gitignored `data/`. Fictional cases also make evals shareable
and uploadable to LangSmith without masking concerns ([[ADR-041-evaluations]], [[Privacy model]]).

## Related

- [[data-folder]]
- [[evals-suites]]
- [[Evaluation runs folder]]
- [[Runbook - evaluations]]
- [[Saturated eval set]]
- [[Storage MOC]]
