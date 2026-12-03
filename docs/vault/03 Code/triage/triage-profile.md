---
type: module
tags: [jobhunt/module, jobhunt/triage, jobhunt/privacy]
source: src/jobhunt/triage/profile.py
milestone: M2
aliases: [triage/profile.py, jobhunt.triage.profile, load_fit_profile, FitProfile, ProfileMissing]
---
# triage-profile

> Loads the candidate profile the fit assessment reads, masked of private values before it leaves the machine, with a hash that keys the LLM cache.

## Purpose
Data minimisation before every LLM call ([[ADR-016-profile-minimisation]]): the model needs skills
and experience, not a name or contact details. Every value in `data/private_values.txt` and every
e-mail address is replaced by `[redacted]`. The hash of the *masked* text goes into the cache key and
the verdict stamp: editing the profile invalidates cached assessments; nothing else does.

## Where it sits
- Called by `select_jobs` (hash only, fails early) and `_job_and_profile` (text) in [[triage-nodes]].
- Also used by [[answers-nodes]] and by [[cli]] (`jobhunt doctor` reports masked size, `ProfileMissing`).
- Uses `literal_patterns`, `load_private_values`, `mask` from [[core-pii]].

## Key contents
| Name | Kind | What it does |
|---|---|---|
| `MAX_PROFILE_CHARS` | const 12,000 | cap on the masked text |
| `ProfileMissing` | exception (`FileNotFoundError`) | no `data/profile.md`; message points to the sample template or `--no-llm` |
| `FitProfile` | frozen dataclass | `text` (masked), `hash` (sha256, 16 chars) |
| `load_fit_profile(settings)` | function | checks the file exists, calls the cached loader with both files' mtimes |
| `_load(...)` | function (`lru_cache(4)`) | strip HTML comments (template instructions) → mask → collapse blank lines → cap |

## How it works
The mtimes of `profile.md` and `private_values.txt` are part of the `lru_cache` key, so the parallel `assess_fit` tasks read and mask the file once, and an edit is picked up on the next call.

## Design decisions
[[ADR-016-profile-minimisation]] · [[ADR-006-personal-data]] · [[ADR-015-llm-cache]]

## Concepts used
[[Profile minimisation]] · [[Reversible masking]] · [[Prompt version]]

## Libraries
[[lib-python-stdlib]] (`functools.lru_cache`, `hashlib`, `re`).

## Config and data
[[data-profile]] · [[data-private-values]] · template in [[samples-folder]] (`samples/profile.example.md`).

## Tests
[[Test suite#test_triage_scoring.py]] (`test_profile_is_masked_before_any_llm`) · [[Test suite#test_triage_graph.py]] (`test_missing_profile_fails_before_any_work`, `test_profile_change_retriages_everything`).

## Gotchas
- Location and work authorisation are enforced by [[triage-rules]], not the model; the profile need not state them.
- Masking here is one-way (`[redacted]`); the tracker uses the reversible `Masker` instead ([[tracker-prompts]]).

## Related
[[triage-nodes]] · [[core-pii]] · [[data-profile]] · [[Privacy model]] · [[ADR-016-profile-minimisation]] · [[pkg-triage]]
