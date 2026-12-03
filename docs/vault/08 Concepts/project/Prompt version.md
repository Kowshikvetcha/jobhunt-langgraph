---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/llm]
source: src/jobhunt/triage/prompts.py, src/jobhunt/triage/nodes.py, src/jobhunt/evals/harness.py
milestone: M2
aliases: [PROMPT_VERSION, verdict stamp, triage_version]
---
# Prompt version

> **In one sentence:** a constant `PROMPT_VERSION` per LLM step, bumped whenever a prompt or schema changes, and included in cache keys, verdict stamps and eval reports so old answers are never reused for a new question.

## Why it matters here
A changed prompt is a different question. Without the version, the LLM cache would replay old answers and decided jobs would never see a better prompt.

## How jobhunt uses it
| Constant | Value | Module |
|---|---|---|
| triage | `fit-v4` | [[triage-prompts]] |
| answers | `answer-v1` | [[answers-prompts]] |
| tailor | `tailor-v1` | [[tailor-prompts]] |
| tracker | `mail-v1` | [[tracker-prompts]] |

- `fit_cache_key` / `judge_cache_key` hash it with the task ([[CachePolicy]]).
- `triage_version(settings_version, llm_on, profile_hash)` in [[triage-nodes]] stamps each verdict with settings + prompt version (or `rules-only`) + profile hash; a different stamp re-checks the job.
- `evals.harness.versions()` records the versions in every eval report ([[evals-harness]]).

## The shape
```python
def triage_version(settings_version: str, llm_on: bool, profile_hash: str) -> str:
    parts = [settings_version, PROMPT_VERSION if llm_on else "rules-only", profile_hash]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]
```

## Gotchas
- Bumping it costs money: the model is asked again and every job re-checked.
- The triage prompt went through four versions; the labelled eval set caught each regression.

## Learn more
[[Ch05-llm-nodes]] · [[Ch06-models-judges-cost]] · [[ADR-015-llm-cache]]

## Related
[[CachePolicy]] · [[Profile minimisation]] · [[LangSmith evaluations]] · [[table-triage]]
