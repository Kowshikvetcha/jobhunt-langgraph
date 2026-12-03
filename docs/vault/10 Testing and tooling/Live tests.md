---
type: testing
tags: [jobhunt/testing, jobhunt/models]
source: tests/test_live_models.py, tests/test_live_triage_eval.py, pyproject.toml
aliases: [pytest -m live, live marker, smoke tests]
---

# Live tests

> **The only tests that call a real model provider: one smoke call per model role, and the triage LLM stage against a labelled sample set. Deselected by default; run them with `uv run pytest -m live`.**

## How the marker works

- `pyproject.toml` `[tool.pytest.ini_options]` declares the marker `live` ("calls a real model provider (needs API keys)") and sets `addopts = "-m 'not live'"`, so a plain `uv run pytest` never spends money ([[config-pyproject]]).
- Both files set `pytestmark = pytest.mark.live` at module level.
- `uv run pytest -m live` overrides the default selection (the last `-m` wins).

| File | Run | Cost (from its docstring) |
|---|---|---|
| `tests/test_live_models.py` | `uv run pytest -m live` | a fraction of a cent |
| `tests/test_live_triage_eval.py` | `uv run pytest -m live tests/test_live_triage_eval.py -s` | about $0.02 |

## test_live_models.py — one call per role

- `test_chat_role_structured_output[fast|smart|judge]` (parametrized over `CHAT_ROLES`): asks each role for a tiny pydantic object (`Echo(word="pong")`) through `with_structured_output`, inside `services.budget.atrack(role)`. It also asserts the provider returned token usage: without it the [[LLM budget]] could not count the call.
- `test_embeddings_role`: one embedding; its length must equal `dims` from `config/models.toml`.
- **Why it exists:** after switching a role to another provider or model in `data/models.toml`, this is the test that proves the switch works ([[Model roles]], [[ADR-003-model-roles]]).

## test_live_triage_eval.py — the labelled sample set

- Runs `evaluate()` from [[triage-evaluation]] over the 10 fictional postings in `samples/triage_eval.jsonl`, against the sample profile `samples/profile.example.md` (never your own profile).
- Prints one line per case (`ok`/`BAD`, label, verdict, fit score, whether the judge ran) with `-s`; passes if at least 75% of labelled cases (not `either`) are correct.
- The same set is run from the CLI by [[CLI reference#jobhunt eval-triage]]; the fuller M10 suites live in [[evals-suites]] ([[Runbook - evaluations]]).

## What they need

- Unlike the offline suite, they do NOT use the `home` fixture: `build_services()` reads the real project root, so they use `config/models.toml` merged with your `data/models.toml`, and the project `.env` via [[core-env]].
- Variables (names only, see [[env-file]]): `OPENAI_API_KEY` for the default roles; `ANTHROPIC_API_KEY` / `GOOGLE_API_KEY` only if a role is switched to that provider. LangSmith keys are not needed: the tests do not wrap their calls in `traced()` ([[core-tracing]]).
- Spend is recorded in `llm_usage` of the real [[Domain database]] ([[table-llm_usage]]) and counts against the day's cap.

## Gotchas

- A failure here is usually configuration (key missing, model name wrong, provider not returning usage), not code: the offline [[Test suite]] already covers the logic with fakes.
- Model output varies; the triage threshold (75%) leaves room for one or two borderline disagreements.

## Related

- [[Test suite]]
- [[Test fakes and fixtures]]
- [[core-models]]
- [[core-services]]
- [[lib-openai-models]]
- [[config-models]]
- [[Ch06-models-judges-cost]]
- [[Ch17-evaluating-llm-systems]]
