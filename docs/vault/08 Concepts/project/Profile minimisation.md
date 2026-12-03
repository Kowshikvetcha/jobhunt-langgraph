---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/privacy]
source: src/jobhunt/triage/profile.py
milestone: M2
aliases: [data minimisation, load_fit_profile, FitProfile, "[redacted]"]
---
# Profile minimisation

> **In one sentence:** the fit assessment sees your skills and experience, never your identity: every private value and e-mail address in `data/profile.md` becomes `[redacted]` before the text leaves the machine.

## Why it matters here
Judging fit needs what you can do, not who you are. Sending less is the strongest privacy control ([[ADR-016-profile-minimisation]]).

## How jobhunt uses it
- `load_fit_profile(settings)` in [[triage-profile]] reads [[data-profile]], masks with values from [[data-private-values]] (`mask(..., token="[redacted]")`), caps it at `MAX_PROFILE_CHARS` (12,000) and returns a `FitProfile(text, hash)`.
- The **hash of the masked text** goes into the [[CachePolicy]] key and the verdict stamp: editing your profile re-triages everything; nothing else does.
- [[Facts file]] values are never sent to any LLM ([[ADR-022-facts-and-sensitive-answers]]).

## The shape
```python
@functools.lru_cache(maxsize=4)   # keyed by both files' mtimes
def _load(path, _mtime1, values_path, _mtime2) -> FitProfile:
    text = re.sub(r"<!--.*?-->", "", raw, flags=re.S)       # template instructions
    text = mask(text, patterns, token="[redacted]")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()[:MAX_PROFILE_CHARS]
    return FitProfile(text=text, hash=hashlib.sha256(text.encode()).hexdigest()[:16])
```

## Gotchas
- A missing profile fails triage before any work (`test_missing_profile_fails_before_any_work`).
- The profile is the first part of every prompt, so provider prefix caching bills the repeat cheaper.

## Learn more
[[Ch05-llm-nodes]] · [[Ch06-models-judges-cost]] · [[ADR-016-profile-minimisation]]

## Related
[[Reversible masking]] · [[Privacy model]] · [[data-profile]] · [[Triage (graph)]]
