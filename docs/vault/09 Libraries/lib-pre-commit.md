---
type: library
tags: [jobhunt/library, jobhunt/tooling, jobhunt/privacy]
source: .pre-commit-config.yaml, pyproject.toml, uv.lock
milestone: M0
aliases: [pre-commit]
---

# lib-pre-commit

> **The git-hook framework that blocks a commit containing personal data or failing ruff. Install it once with `uv run pre-commit install`.**

## Version
- Dev group: `pre-commit>=4.0`; locked **4.7.0**.

## The hooks (`.pre-commit-config.yaml`, `repo: local`, `language: system`)
| id | entry | on |
|---|---|---|
| `pii-guard` | `uv run python scripts/pii_guard.py` | every staged file |
| `ruff-check` | `uv run ruff check --fix` | Python files |
| `ruff-format` | `uv run ruff format` | Python files |

## Why
- [[ADR-006-personal-data]]: the repo is public. The guard rejects files under `data/` or `state/`, `.env` files (except `.env.example`), any value from `data/private_values.txt`, and e-mail addresses outside example domains. It never prints the matched value.
- [[ADR-004-own-environment]]: hooks run through `uv run` with the project's own Python, not a system one.

## Gotchas
- The guard is only as good as `data/private_values.txt` ([[data-private-values]]).

## Related
- [[Pre-commit and PII guard]]
- [[lib-ruff]]
- [[core-pii]]
- [[Privacy model]]
- [[lib-uv]]
